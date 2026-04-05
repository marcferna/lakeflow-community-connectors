"""Linear community connector for Lakeflow Connect.

Ingests issues, projects, teams, cycles, comments, users, and labels from
the Linear GraphQL API (https://api.linear.app/graphql) using CDC with
updatedAt as the cursor field.

Implements SupportsPartitionedStream for parallel reads via time-range
partitioning on the updatedAt filter.
"""

import time
from datetime import datetime, timedelta, timezone
from typing import Iterator, Sequence

import requests
from pyspark.sql.types import StructType

from databricks.labs.community_connector.interface import (
    LakeflowConnect,
    SupportsPartitionedStream,
)
from databricks.labs.community_connector.sources.linear.linear_schemas import (
    GRAPHQL_ENDPOINT,
    INITIAL_BACKOFF,
    MAX_RETRIES,
    OAUTH_TOKEN_URL,
    PAGE_SIZE,
    QUERY_FIELD_MAP,
    REQUEST_TIMEOUT,
    SUPPORTED_TABLES,
    TABLE_FIELDS,
    TABLE_METADATA,
    TABLE_PAGE_SIZE,
    TABLE_SCHEMAS,
)


def _flatten_nodes(record: dict) -> dict:
    """Flatten connection fields (e.g. labels.nodes -> labels) in a record."""
    out = {}
    for key, value in record.items():
        if isinstance(value, dict) and "nodes" in value and len(value) == 1:
            out[key] = value["nodes"]
        elif isinstance(value, dict):
            out[key] = _flatten_nodes(value)
        else:
            out[key] = value
    return out


class LinearLakeflowConnect(LakeflowConnect, SupportsPartitionedStream):
    """LakeflowConnect + SupportsPartitionedStream for the Linear GraphQL API."""

    def __init__(self, options: dict[str, str]) -> None:
        super().__init__(options)

        # Resolve auth token
        self._api_key = options.get("api_key")
        if not self._api_key:
            # OAuth flow: exchange refresh token for access token
            self._api_key = self._exchange_oauth_token(options)

        if not self._api_key:
            raise ValueError(
                "Linear connector requires 'api_key' or OAuth credentials "
                "(client_id, client_secret, refresh_token) in options"
            )

        self._session = requests.Session()
        self._session.headers.update(
            {
                "Authorization": self._api_key,
                "Content-Type": "application/json",
            }
        )

        # Cap at init time for termination guarantee.
        self._init_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

        # Track whether lookback has been applied in the current trigger.
        self._lookback_applied: dict[str, bool] = {}

    @staticmethod
    def _exchange_oauth_token(options: dict[str, str]) -> str | None:
        """Exchange OAuth refresh token for an access token."""
        client_id = options.get("client_id")
        client_secret = options.get("client_secret")
        refresh_token = options.get("refresh_token")
        if not (client_id and client_secret and refresh_token):
            return None

        resp = requests.post(
            OAUTH_TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": client_id,
                "client_secret": client_secret,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"Failed to exchange OAuth token: {resp.status_code} {resp.text}")
        token_data = resp.json()
        access_token = token_data.get("access_token")
        if not access_token:
            raise RuntimeError(f"No access_token in OAuth response: {token_data}")
        return f"Bearer {access_token}"

    # ── GraphQL helpers ──────────────────────────────────────────────────

    def _graphql_request(self, query: str, variables: dict | None = None) -> dict:
        """Execute a GraphQL request with retry on rate limit / server errors."""
        payload: dict = {"query": query}
        if variables:
            payload["variables"] = variables

        backoff = INITIAL_BACKOFF
        last_resp = None

        for attempt in range(MAX_RETRIES):
            resp = self._session.post(
                GRAPHQL_ENDPOINT,
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )
            last_resp = resp

            # Check for rate limiting via error extension code
            if resp.status_code == 200:
                body = resp.json()
                errors = body.get("errors", [])
                is_rate_limited = any(
                    (e.get("extensions") or {}).get("code") == "RATELIMITED"
                    for e in errors
                )
                if not is_rate_limited:
                    if errors and not body.get("data"):
                        raise RuntimeError(f"GraphQL errors: {errors}")
                    return body

            # Retry on: rate limited, server error, or 400 complexity errors
            # Linear returns 400 with "Query too complex" under load
            retriable = resp.status_code in (429, 500, 502, 503) or (resp.status_code == 200)
            if resp.status_code == 400:
                try:
                    err_body = resp.json()
                    err_msgs = [e.get("message", "") for e in err_body.get("errors", [])]
                    retriable = any("complex" in m.lower() or "rate" in m.lower() for m in err_msgs)
                except Exception:
                    pass

            if retriable:
                if attempt < MAX_RETRIES - 1:
                    time.sleep(backoff)
                    backoff *= 2
                continue

            # Non-retriable error
            resp.raise_for_status()

        if last_resp is not None:
            try:
                body = last_resp.json()
            except Exception:
                body = {}
            errors = body.get("errors", [])
            if errors:
                raise RuntimeError(f"GraphQL errors after retries: {errors}")
            # Include response body in error for debugging
            try:
                detail = last_resp.text[:500]
            except Exception:
                detail = ""
            raise RuntimeError(
                f"GraphQL request failed after {MAX_RETRIES} retries: "
                f"HTTP {last_resp.status_code} - {detail}"
            )

        raise RuntimeError("GraphQL request failed after retries")

    def _build_query(
        self,
        table_name: str,
        page_size: int,
        cursor: str | None = None,
        updated_after: str | None = None,
        updated_before: str | None = None,
    ) -> tuple[str, dict]:
        """Build the GraphQL query and variables for a table."""
        query_field = QUERY_FIELD_MAP[table_name]
        fields = TABLE_FIELDS[table_name]

        # Build filter clause
        variables: dict = {"first": page_size}
        var_declarations = ["$first: Int"]

        if cursor:
            variables["after"] = cursor
            var_declarations.append("$after: String")

        # Combine updatedAt conditions into a single filter object
        updated_at_parts = []
        if updated_after:
            updated_at_parts.append(f'gt: "{updated_after}"')
        if updated_before:
            updated_at_parts.append(f'lte: "{updated_before}"')

        filter_str = ""
        if updated_at_parts:
            filter_str = f", filter: {{ updatedAt: {{ {', '.join(updated_at_parts)} }} }}"

        after_str = ", after: $after" if cursor else ""
        var_decl_str = ", ".join(var_declarations)

        query = f"""
        query ListRecords({var_decl_str}) {{
          {query_field}(
            first: $first
            {after_str}
            orderBy: updatedAt
            includeArchived: true
            {filter_str}
          ) {{
            nodes {{
              {fields}
            }}
            pageInfo {{
              hasNextPage
              endCursor
            }}
          }}
        }}
        """

        return query, variables

    def _fetch_all_pages(
        self,
        table_name: str,
        page_size: int,
        updated_after: str | None = None,
        updated_before: str | None = None,
        max_records: int | None = None,
    ) -> list[dict]:
        """Fetch all pages for a table query, respecting max_records."""
        query_field = QUERY_FIELD_MAP[table_name]
        records: list[dict] = []
        cursor: str | None = None

        while True:
            query, variables = self._build_query(
                table_name,
                page_size,
                cursor=cursor,
                updated_after=updated_after,
                updated_before=updated_before,
            )

            body = self._graphql_request(query, variables)
            data = body.get("data", {}).get(query_field, {})
            nodes = data.get("nodes", [])
            page_info = data.get("pageInfo", {})

            for node in nodes:
                records.append(_flatten_nodes(node))
                if max_records and len(records) >= max_records:
                    return records

            if not page_info.get("hasNextPage"):
                break
            cursor = page_info.get("endCursor")
            if not cursor:
                break

        return records

    # ── LakeflowConnect interface ────────────────────────────────────────

    def list_tables(self) -> list[str]:
        return SUPPORTED_TABLES.copy()

    def get_table_schema(self, table_name: str, table_options: dict[str, str]) -> StructType:
        self._validate_table(table_name)
        return TABLE_SCHEMAS[table_name]

    def read_table_metadata(self, table_name: str, table_options: dict[str, str]) -> dict:
        self._validate_table(table_name)
        return dict(TABLE_METADATA[table_name])

    def read_table(
        self, table_name: str, start_offset: dict, table_options: dict[str, str]
    ) -> tuple[Iterator[dict], dict]:
        """Incremental CDC read used by simpleStreamReader fallback.

        Uses updatedAt filter with max_records_per_batch to bound each microbatch.
        """
        self._validate_table(table_name)

        cursor_ts = start_offset.get("cursor") if start_offset else None

        # Short-circuit at init time
        if cursor_ts and cursor_ts >= self._init_ts:
            return iter([]), start_offset

        max_records = int(table_options.get("max_records_per_batch", "500"))
        default_page = TABLE_PAGE_SIZE.get(table_name, PAGE_SIZE)
        page_size = int(table_options.get("page_size", str(default_page)))
        lookback_seconds = int(table_options.get("lookback_seconds", "1800"))

        # Apply lookback only on first read of the trigger
        query_since = cursor_ts
        if query_since and not self._lookback_applied.get(table_name, False):
            dt = datetime.fromisoformat(query_since.replace("Z", "+00:00"))
            dt -= timedelta(seconds=lookback_seconds)
            query_since = dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
            self._lookback_applied[table_name] = True

        records = self._fetch_all_pages(
            table_name,
            page_size=page_size,
            updated_after=query_since,
            max_records=max_records,
        )

        if not records:
            return iter([]), start_offset or {}

        max_updated = max(r.get("updatedAt", "") for r in records)
        end_offset = {"cursor": max_updated}

        # Cap at init time
        if max_updated > self._init_ts:
            end_offset = {"cursor": self._init_ts}

        if start_offset and start_offset == end_offset:
            return iter([]), start_offset

        return iter(records), end_offset

    # ── SupportsPartitionedStream interface ──────────────────────────────

    def is_partitioned(self, table_name: str) -> bool:
        """All tables support partitioned streaming."""
        return True

    def latest_offset(
        self,
        table_name: str,
        table_options: dict[str, str],
        start_offset: dict | None = None,
    ) -> dict:
        """Lightweight check: query 1 record ordered by updatedAt to find the high-water mark.

        Returns {"cursor": "<ISO timestamp>"}.
        """
        self._validate_table(table_name)

        query_field = QUERY_FIELD_MAP[table_name]
        fields = "updatedAt"

        query = f"""
        query LatestOffset {{
          {query_field}(
            first: 1
            orderBy: updatedAt
            includeArchived: true
          ) {{
            nodes {{
              {fields}
            }}
          }}
        }}
        """

        body = self._graphql_request(query)
        nodes = body.get("data", {}).get(query_field, {}).get("nodes", [])

        if not nodes:
            # No data at all — return init_ts so we don't loop forever
            return {"cursor": self._init_ts}

        latest_ts = nodes[0].get("updatedAt", self._init_ts)

        # Cap at init time
        if latest_ts > self._init_ts:
            latest_ts = self._init_ts

        return {"cursor": latest_ts}

    def get_partitions(
        self,
        table_name: str,
        table_options: dict[str, str],
        start_offset: dict | None = None,
        end_offset: dict | None = None,
    ) -> Sequence[dict]:
        """Split a time range into partitions based on window_seconds.

        For batch reads (both offsets None): partition the entire time range
        from start_timestamp (or epoch) to now.

        For streaming micro-batches: partition (start_offset, end_offset] into
        windows of window_seconds each.
        """
        self._validate_table(table_name)

        if start_offset is not None and end_offset is not None:
            if start_offset == end_offset:
                return []

        window_seconds = int(table_options.get("window_seconds", "2592000"))  # 30 days

        # Determine time boundaries
        if start_offset and start_offset.get("cursor"):
            range_start = start_offset["cursor"]
        else:
            # First micro-batch or batch read: use start_timestamp or a sensible default
            range_start = table_options.get("start_timestamp", "2020-01-01T00:00:00.000Z")

        if end_offset and end_offset.get("cursor"):
            range_end = end_offset["cursor"]
        else:
            range_end = self._init_ts

        if range_start >= range_end:
            return []

        # Split into windows
        partitions = []
        current = range_start
        while current < range_end:
            dt = datetime.fromisoformat(current.replace("Z", "+00:00"))
            window_end_dt = dt + timedelta(seconds=window_seconds)
            window_end = window_end_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")

            if window_end > range_end:
                window_end = range_end

            partitions.append(
                {
                    "updated_after": current,
                    "updated_before": window_end,
                }
            )
            current = window_end

        return partitions

    def read_partition(
        self, table_name: str, partition: dict, table_options: dict[str, str]
    ) -> Iterator[dict]:
        """Read records for a single time-range partition.

        Runs on executors — re-uses self._session (recreated if needed).
        """
        self._validate_table(table_name)

        updated_after = partition.get("updated_after")
        updated_before = partition.get("updated_before")
        default_page = TABLE_PAGE_SIZE.get(table_name, PAGE_SIZE)
        page_size = int(table_options.get("page_size", str(default_page)))
        max_records = int(table_options.get("max_records_per_batch", "5000"))

        records = self._fetch_all_pages(
            table_name,
            page_size=page_size,
            updated_after=updated_after,
            updated_before=updated_before,
            max_records=max_records,
        )

        return iter(records)

    # ── Internal helpers ─────────────────────────────────────────────────

    def _validate_table(self, table_name: str) -> None:
        if table_name not in SUPPORTED_TABLES:
            raise ValueError(
                f"Table '{table_name}' is not supported. "
                f"Supported tables: {SUPPORTED_TABLES}"
            )
