"""Tests for the Linear community connector.

Runs the standard LakeflowConnectTests suite and adds partitioned-stream-specific
tests for latest_offset, get_partitions, and read_partition.
"""

import json

import pytest
from pyspark.sql.types import StructType

from databricks.labs.community_connector.sources.linear.linear import (
    LinearLakeflowConnect,
)
from databricks.labs.community_connector.libs.utils import parse_value
from tests.unit.sources.test_suite import LakeflowConnectTests

TABLES_TO_TEST = ["issues", "projects", "teams", "cycles", "comments", "users", "labels"]


class TestLinearConnector(LakeflowConnectTests):
    connector_class = LinearLakeflowConnect
    sample_records = 50

    # ------------------------------------------------------------------
    # Partitioned stream: latest_offset
    # ------------------------------------------------------------------

    def test_latest_offset_returns_cursor_dict(self):
        """latest_offset returns a dict with a 'cursor' key for every table."""
        errors = []
        for table in TABLES_TO_TEST:
            try:
                offset = self.connector.latest_offset(table, self._opts(table))
                if not isinstance(offset, dict):
                    errors.append(
                        f"[{table}] latest_offset returned {type(offset).__name__}, expected dict."
                    )
                    continue
                if "cursor" not in offset:
                    errors.append(
                        f"[{table}] latest_offset missing 'cursor' key. Got: {offset}"
                    )
                    continue
                # Must be JSON-serializable
                try:
                    json.dumps(offset)
                except (TypeError, ValueError) as e:
                    errors.append(
                        f"[{table}] latest_offset not JSON-serializable: {e}"
                    )
            except Exception as e:
                errors.append(f"[{table}] latest_offset raised: {e}")
        if errors:
            pytest.fail("\n\n".join(errors))

    # ------------------------------------------------------------------
    # Partitioned stream: get_partitions
    # ------------------------------------------------------------------

    def test_get_partitions_returns_sequence(self):
        """get_partitions returns a list of JSON-serializable partition dicts."""
        errors = []
        for table in TABLES_TO_TEST:
            try:
                end_offset = self.connector.latest_offset(table, self._opts(table))
                partitions = self.connector.get_partitions(
                    table,
                    {**self._opts(table), "window_seconds": "86400"},
                    start_offset=None,
                    end_offset=end_offset,
                )
                if not isinstance(partitions, (list, tuple)):
                    errors.append(
                        f"[{table}] get_partitions returned {type(partitions).__name__}, "
                        f"expected list/tuple."
                    )
                    continue
                for i, p in enumerate(partitions):
                    if not isinstance(p, dict):
                        errors.append(
                            f"[{table}] Partition {i} is {type(p).__name__}, expected dict."
                        )
                        break
                    try:
                        json.dumps(p)
                    except (TypeError, ValueError) as e:
                        errors.append(
                            f"[{table}] Partition {i} not JSON-serializable: {e}"
                        )
                        break
            except Exception as e:
                errors.append(f"[{table}] get_partitions raised: {e}")
        if errors:
            pytest.fail("\n\n".join(errors))

    def test_get_partitions_empty_when_equal_offsets(self):
        """get_partitions returns empty when start_offset == end_offset."""
        table = TABLES_TO_TEST[0]
        offset = self.connector.latest_offset(table, self._opts(table))
        partitions = self.connector.get_partitions(
            table, self._opts(table), start_offset=offset, end_offset=offset
        )
        assert partitions == [], (
            f"Expected empty partitions when start==end, got {len(partitions)} partitions."
        )

    # ------------------------------------------------------------------
    # Partitioned stream: read_partition
    # ------------------------------------------------------------------

    def test_read_partition_returns_valid_records(self):
        """read_partition returns records that parse against the table schema."""
        errors = []
        for table in TABLES_TO_TEST:
            try:
                end_offset = self.connector.latest_offset(table, self._opts(table))
                partitions = self.connector.get_partitions(
                    table,
                    {**self._opts(table), "window_seconds": "86400"},
                    start_offset=None,
                    end_offset=end_offset,
                )
                if not partitions:
                    # No data for this table, skip
                    continue

                # Read only the last partition (most likely to have data)
                partition = partitions[-1]
                iterator = self.connector.read_partition(
                    table, partition, self._opts(table)
                )
                if not hasattr(iterator, "__iter__"):
                    errors.append(
                        f"[{table}] read_partition returned non-iterable: "
                        f"{type(iterator).__name__}."
                    )
                    continue

                schema = self.connector.get_table_schema(table, self._opts(table))
                records = []
                for rec in iterator:
                    if not isinstance(rec, dict):
                        errors.append(
                            f"[{table}] read_partition yielded {type(rec).__name__}, "
                            f"expected dict."
                        )
                        break
                    records.append(rec)
                    if len(records) >= self.sample_records:
                        break

                # Validate records against schema
                for i, rec in enumerate(records):
                    try:
                        parse_value(rec, schema)
                    except Exception as e:
                        errors.append(
                            f"[{table}] Record {i} from read_partition failed "
                            f"schema parsing: {e}"
                        )
                        break

            except Exception as e:
                errors.append(f"[{table}] read_partition test raised: {e}")
        if errors:
            pytest.fail("\n\n".join(errors))
