import json
from unittest.mock import patch, MagicMock
import hive_mcp_server.tools.hive_tools as ht


def test_get_schema_lists_tables():
    cursor = MagicMock()
    cursor.fetchall.return_value = [("users",), ("orders",)]
    conn = MagicMock()
    conn.cursor.return_value = cursor
    with patch.object(ht, "get_db_connection", return_value=conn):
        out = ht.get_schema()
    assert json.loads(out) == ["users", "orders"]
    cursor.execute.assert_called_once_with("SHOW TABLES")
    conn.close.assert_called_once()


def test_get_schema_error_returned_as_string():
    conn = MagicMock()
    conn.cursor.side_effect = RuntimeError("no db")
    with patch.object(ht, "get_db_connection", return_value=conn):
        out = ht.get_schema()
    assert "no db" in out
    conn.close.assert_called_once()
