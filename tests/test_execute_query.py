import json
from unittest.mock import patch, MagicMock
import hive_mcp_server.tools.hive_tools as ht


def _mock_conn(description, rows):
    cursor = MagicMock()
    cursor.description = description
    cursor.fetchall.return_value = rows
    conn = MagicMock()
    conn.cursor.return_value = cursor
    return conn, cursor


def test_select_returns_json_rows():
    conn, cursor = _mock_conn(
        [("id", "INT"), ("name", "STRING")],
        [(1, "alice"), (2, "bob")],
    )
    with patch.object(ht, "get_db_connection", return_value=conn):
        out = ht.execute_query("SELECT id, name FROM users")
    assert json.loads(out) == [
        {"id": 1, "name": "alice"},
        {"id": 2, "name": "bob"},
    ]
    conn.close.assert_called_once()


def test_show_prefix_accepted():
    conn, cursor = _mock_conn(
        [("database_name", "STRING")],
        [("default",), ("tpcds",)],
    )
    with patch.object(ht, "get_db_connection", return_value=conn) as mock_conn:
        out = ht.execute_query("SHOW DATABASES")
    assert mock_conn.called
    assert json.loads(out) == [
        {"database_name": "default"},
        {"database_name": "tpcds"},
    ]


def test_write_query_rejected():
    with patch.object(ht, "get_db_connection") as mock_conn:
        out = ht.execute_query("DROP TABLE users")
    assert "read-only" in out.lower()
    mock_conn.assert_not_called()


def test_error_returned_as_string():
    conn = MagicMock()
    conn.cursor.side_effect = RuntimeError("boom")
    with patch.object(ht, "get_db_connection", return_value=conn):
        out = ht.execute_query("SELECT 1")
    assert "boom" in out
    conn.close.assert_called_once()
