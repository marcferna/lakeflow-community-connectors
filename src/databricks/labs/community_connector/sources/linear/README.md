# Lakeflow Linear Community Connector

This documentation describes how to configure and use the **Linear** Lakeflow community connector to ingest data from the Linear GraphQL API into Databricks.


## Prerequisites

- **Linear workspace**: You need a Linear workspace with access to the issues, projects, teams, and other objects you want to read.
- **Authentication** (choose one):
  - **Personal API Key** (recommended): Generate a key from your Linear workspace under **Settings > Security & access > Personal API keys**. The key grants read access scoped to your workspace membership.
  - **OAuth 2.0 credentials**: A `client_id`, `client_secret`, and `refresh_token` obtained through the Linear OAuth authorization flow. This method is suited for multi-user applications.
- **Network access**: The environment running the connector must be able to reach `https://api.linear.app/graphql`.
- **Lakeflow / Databricks environment**: A workspace where you can register a Lakeflow community connector and run ingestion pipelines.

## Setup

### Required Connection Parameters

Provide the following **connection-level** options when configuring the connector. You must choose one authentication method.

**Option A: Personal API Key (recommended)**

| Name | Type | Required | Description | Example |
|---|---|---|---|---|
| `api_key` | string | yes | Personal API Key for Linear. Generated from **Settings > Security & access > Personal API keys**. Format: `lin_api_xxxxxxxxxxxx`. | `lin_api_abc123def456` |
| `externalOptionsAllowList` | string | yes | Comma-separated list of table-specific option names allowed to pass through to the connector. | `page_size,max_records_per_batch,window_seconds,lookback_seconds,start_timestamp` |

**Option B: OAuth 2.0**

| Name | Type | Required | Description | Example |
|---|---|---|---|---|
| `client_id` | string | yes | OAuth 2.0 client ID from your Linear OAuth application. | `abcdef1234567890` |
| `client_secret` | string | yes | OAuth 2.0 client secret from your Linear OAuth application. | (secret) |
| `refresh_token` | string | yes | Long-lived refresh token obtained via the OAuth authorization flow. | (secret) |
| `externalOptionsAllowList` | string | yes | Comma-separated list of table-specific option names allowed to pass through to the connector. | `page_size,max_records_per_batch,window_seconds,lookback_seconds,start_timestamp` |

The full list of supported table-specific options for `externalOptionsAllowList` is:
`page_size,max_records_per_batch,window_seconds,lookback_seconds,start_timestamp`

> **Note**: Table-specific options such as `page_size` or `start_timestamp` are **not** connection parameters. They are provided per-table via table options in the pipeline specification. These option names must be included in `externalOptionsAllowList` for the connection to allow them.

### Obtaining a Personal API Key

1. Sign in to your Linear workspace.
2. Navigate to **Settings > Security & access > Personal API keys**.
3. Click **Create key**, give it a name, and copy the generated key (format: `lin_api_xxxxxxxxxxxx`).
4. Store the key securely. Use it as the `api_key` connection option.

The key is passed in the `Authorization` header without a `Bearer` prefix. The `read` scope is sufficient for data ingestion.

### Obtaining OAuth 2.0 Credentials

1. In your Linear workspace, navigate to **Settings > Security & access > Webhooks & integrations**.
2. Create a new OAuth application to obtain a `client_id` and `client_secret`.
3. Complete the OAuth authorization flow to obtain a `refresh_token`. Request the `read` scope.
4. The connector exchanges the refresh token for a short-lived access token (24-hour validity) at runtime. No interactive browser flow is required during pipeline execution.

### Create a Unity Catalog Connection

A Unity Catalog connection for this connector can be created in two ways via the UI:

1. Follow the **Lakeflow Community Connector** UI flow from the **Add Data** page.
2. Select any existing Lakeflow Community Connector connection for this source or create a new one.
3. Set `externalOptionsAllowList` to `page_size,max_records_per_batch,window_seconds,lookback_seconds,start_timestamp` (required for this connector to pass table-specific options).

The connection can also be created using the standard Unity Catalog API.


## Supported Objects

The Linear connector exposes a **static list** of 7 tables:

- `issues`
- `projects`
- `teams`
- `cycles`
- `comments`
- `users`
- `labels`

### Object summary, primary keys, and ingestion mode

All tables use CDC (change data capture) ingestion with `updatedAt` as the cursor field. The connector tracks the maximum `updatedAt` timestamp seen and uses it as a filter on subsequent reads to fetch only changed records.

| Table | Description | Ingestion Type | Primary Key | Incremental Cursor |
|---|---|---|---|---|
| `issues` | Tasks and bugs tracked in Linear | `cdc` | `id` (UUID) | `updatedAt` |
| `projects` | Groupings of related issues toward a goal | `cdc` | `id` (UUID) | `updatedAt` |
| `teams` | Organizational teams within a workspace | `cdc` | `id` (UUID) | `updatedAt` |
| `cycles` | Time-boxed sprints scoped to a team | `cdc` | `id` (UUID) | `updatedAt` |
| `comments` | Comments on issues | `cdc` | `id` (UUID) | `updatedAt` |
| `users` | Workspace members (including bots and guests) | `cdc` | `id` (UUID) | `updatedAt` |
| `labels` | Labels for categorizing issues (supports parent/child hierarchy) | `cdc` | `id` (UUID) | `updatedAt` |

### Delete handling

Linear does not expose a deleted-records API. Objects that are archived include a non-null `archivedAt` timestamp and are captured by the connector (queries use `includeArchived: true`). Issues that are moved to trash have `trashed: true`. Permanently deleted objects are not returned by the API. The ingestion type is `cdc` (upserts only), not `cdc_with_deletes`.

### Schema highlights

- **`issues`**: Includes nested structs for `state`, `assignee`, `creator`, `team`, `project`, `cycle`, and `parent`. The `labels` field is an array of label references. The `identifier` field (e.g., `ENG-123`) is the human-readable issue key. `priority` is an integer enum (0 = No Priority, 1 = Urgent, 2 = High, 3 = Medium, 4 = Low).
- **`projects`**: Includes nested `lead` (user), `teams` (array), `members` (array), and `status` struct. The `progress` field is a float from 0.0 to 1.0. The `health` field is an enum string (`onTrack`, `atRisk`, `offTrack`).
- **`teams`**: Includes a `members` array of user references.
- **`cycles`**: Includes historical metric arrays (`scopeHistory`, `completedIssueCountHistory`, `completedScopeHistory`, `issueCountHistory`) and a nested `team` reference.
- **`comments`**: Includes nested `issue` and `user` references, and an optional `parent` for threaded replies.
- **`users`**: Includes `active`, `admin`, and `guest` boolean flags. Deactivated members have `active: false`.
- **`labels`**: Supports parent/child hierarchy via `parent` and `children` fields. Includes nested `team` and `creator` references.


## Table Configurations

### Source & Destination

These are set directly under each `table` object in the pipeline spec:

| Option | Required | Description |
|---|---|---|
| `source_table` | Yes | Table name in the source system |
| `destination_catalog` | No | Target catalog (defaults to pipeline's default) |
| `destination_schema` | No | Target schema (defaults to pipeline's default) |
| `destination_table` | No | Target table name (defaults to `source_table`) |

### Common `table_configuration` options

These are set inside the `table_configuration` map alongside any source-specific options:

| Option | Required | Description |
|---|---|---|
| `scd_type` | No | `SCD_TYPE_1` (default) or `SCD_TYPE_2`. Applicable to all tables since they use CDC ingestion. |
| `primary_keys` | No | List of columns to override the connector's default primary keys |
| `sequence_by` | No | Column used to order records for SCD Type 2 change tracking |

### Source-specific `table_configuration` options

All tables support the same set of optional tuning parameters:

| Option | Required | Default | Description |
|---|---|---|---|
| `page_size` | No | 50 (25 for `projects`) | Number of records per GraphQL page. Higher values fetch faster but consume more of the API complexity budget. Maximum is 250. |
| `max_records_per_batch` | No | 500 (streaming) / 5000 (partitioned) | Maximum number of records returned per micro-batch. Caps the volume of data processed in a single read. |
| `window_seconds` | No | `86400` (1 day) | Size of each time-range partition in seconds for partitioned streaming. Smaller windows create more partitions and enable higher parallelism. |
| `lookback_seconds` | No | `1800` (30 min) | Lookback window applied to the cursor on the first read of each trigger to guard against clock skew and late-arriving updates. |
| `start_timestamp` | No | `2020-01-01T00:00:00.000Z` | Start timestamp for the initial full sync. Records with `updatedAt` before this timestamp are not ingested. |


## Data Type Mapping

Linear GraphQL fields are mapped to Spark types as follows:

| Linear / GraphQL Type | Example Fields | Spark Type | Notes |
|---|---|---|---|
| `ID` (UUID) | `id` | `StringType` | UUID format |
| `String` | `title`, `description`, `body` | `StringType` | UTF-8 text |
| `Float` | `number`, `estimate`, `progress` | `DoubleType` | Semantically integer for `number` but Float in GraphQL schema |
| `Int` | `priority` | `LongType` | Integer enum for priority (0-4) |
| `Boolean` | `trashed`, `active`, `admin`, `private` | `BooleanType` | |
| `DateTime` (ISO 8601) | `createdAt`, `updatedAt`, `archivedAt` | `StringType` | Stored as UTC strings (e.g., `2024-01-15T10:30:00.000Z`); cast to timestamp downstream |
| `TimelessDate` | `dueDate`, `startDate`, `targetDate` | `StringType` | Date without time (e.g., `2024-03-01`) |
| Object | `state`, `assignee`, `team`, `lead` | `StructType` | Nested objects preserved as structs |
| Connection (array) | `labels`, `members`, `teams`, `children` | `ArrayType(StructType)` | Connection `nodes` are flattened into arrays |
| Nullable fields | `assignee`, `project`, `cycle`, `parent` | Same as base type + `null` | Missing nested objects are surfaced as `null` |


## How to Run

### Step 1: Clone/Copy the Source Connector Code

Follow the Lakeflow Community Connector UI, which will guide you through setting up a pipeline using the selected source connector code.

### Step 2: Configure Your Pipeline

1. Update the `pipeline_spec` in the main pipeline file (e.g., `ingest.py`).
2. Set the `connection_name` to the Unity Catalog connection configured with your Linear credentials.
3. Add one or more tables with optional tuning parameters under `table_configuration`.

Example `pipeline_spec` for ingesting issues, projects, and teams:

```json
{
  "pipeline_spec": {
    "connection_name": "linear_connection",
    "object": [
      {
        "table": {
          "source_table": "issues",
          "table_configuration": {
            "start_timestamp": "2024-01-01T00:00:00.000Z"
          }
        }
      },
      {
        "table": {
          "source_table": "projects"
        }
      },
      {
        "table": {
          "source_table": "teams"
        }
      },
      {
        "table": {
          "source_table": "cycles"
        }
      },
      {
        "table": {
          "source_table": "comments",
          "table_configuration": {
            "start_timestamp": "2024-01-01T00:00:00.000Z",
            "page_size": "100"
          }
        }
      },
      {
        "table": {
          "source_table": "users"
        }
      },
      {
        "table": {
          "source_table": "labels"
        }
      }
    ]
  }
}
```

4. (Optional) Customize the source connector code if needed for special use cases.

### Step 3: Run and Schedule the Pipeline

Run the pipeline using your standard Lakeflow / Databricks orchestration (e.g., a scheduled job or workflow). For incremental tables:

- On the **first run**, the connector backfills data from `start_timestamp` (defaults to `2020-01-01`). Set this to a more recent date to limit history.
- On **subsequent runs**, the connector uses the stored cursor (`updatedAt` high-water mark) plus the `lookback_seconds` window to pick up late updates safely.

#### Best Practices

- **Start small**: Begin by syncing one or two tables (e.g., `issues`, `teams`) to validate configuration and data shape before adding all seven.
- **Use incremental sync**: All tables use CDC with `updatedAt`, which minimizes API calls on subsequent runs.
- **Tune partition windows**: For workspaces with large volumes of issues, reduce `window_seconds` (e.g., to `43200` for 12 hours) to increase parallelism across partitions.
- **Respect rate limits**: Linear enforces 5,000 requests per hour and a 3,000,000 complexity-point budget per hour per user. The connector uses exponential backoff on rate-limit errors. If you are running multiple pipelines with the same API key, stagger their schedules.
- **Manage complexity budget**: Tables with deeply nested fields (`issues`, `projects`) use smaller default page sizes (50 and 25, respectively) to stay within the 10,000 per-query complexity limit. Avoid setting `page_size` above 100 for these tables.
- **Set `start_timestamp` appropriately**: For workspaces with years of history, set `start_timestamp` to a recent date to avoid long initial backfills.

#### Troubleshooting

Common issues and how to address them:

- **Authentication failures**:
  - Verify that the `api_key` value is correct and has not been revoked. Keys use the format `lin_api_xxxxxxxxxxxx`.
  - For OAuth, confirm that the `refresh_token` is still valid. Tokens may expire if the OAuth application is modified or the user revokes access.
- **Rate limiting (`RATELIMITED` error in GraphQL response)**:
  - The connector retries automatically with exponential backoff (starting at 1 second, up to 3 retries). If rate limiting persists, reduce the pipeline trigger frequency or lower `page_size`.
  - Check the `X-RateLimit-Requests-Remaining` and `X-RateLimit-Complexity-Remaining` response headers in logs to understand usage.
- **Empty results for a table**:
  - Confirm that the authenticated user has access to the objects. Workspace guests may have restricted visibility.
  - Check `start_timestamp` -- if set to a future date, no records will match.
- **Complexity errors (GraphQL errors about query cost)**:
  - Reduce `page_size` for the affected table. The `projects` and `issues` tables have nested sub-queries that multiply complexity.
- **Missing archived records**:
  - The connector sets `includeArchived: true` on all queries by default. If archived records are missing, verify that they exist in the Linear UI and have not been permanently deleted.
- **Schema mismatches downstream**:
  - The connector uses nested structs and arrays extensively. Ensure downstream tables accept nested types, or explicitly flatten as needed in your transformations.

## References

- Connector implementation: `src/databricks/labs/community_connector/sources/linear/linear.py`
- Connector schemas: `src/databricks/labs/community_connector/sources/linear/linear_schemas.py`
- Connector API documentation: `src/databricks/labs/community_connector/sources/linear/linear_api_doc.md`
- Official Linear developer documentation:
  - GraphQL API: `https://linear.app/developers/graphql`
  - Pagination: `https://linear.app/developers/pagination`
  - Rate limiting: `https://linear.app/developers/rate-limiting`
  - Filtering: `https://linear.app/developers/filtering`
  - OAuth 2.0: `https://linear.app/developers/oauth-2-0-authentication`
