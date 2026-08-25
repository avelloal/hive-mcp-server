import json
import os

from impala.dbapi import connect
from impala.interface import Connection


def _env_bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() == "true"


def get_db_connection() -> Connection:
    """Open a HiveServer2 connection from HIVE_* env vars via impyla."""
    return connect(
        host=os.getenv("HIVE_HOST", "localhost"),
        port=int(os.getenv("HIVE_PORT", "10000")),
        database=os.getenv("HIVE_DATABASE", "default"),
        user=os.getenv("HIVE_USER") or None,
        password=os.getenv("HIVE_PASSWORD") or None,
        auth_mechanism=os.getenv("HIVE_AUTH_MECHANISM", "PLAIN"),
        use_http_transport=_env_bool("HIVE_USE_HTTP_TRANSPORT", False),
        http_path=os.getenv("HIVE_HTTP_PATH", "cliservice"),
        use_ssl=_env_bool("HIVE_USE_SSL", False),
        kerberos_service_name=os.getenv("HIVE_KERBEROS_SERVICE_NAME", "hive"),
    )


_READ_ONLY_PREFIXES = ("select", "show", "describe", "with")


def execute_query(query: str) -> str:
    """Execute a read-only SQL query on Hive and return results as JSON."""
    # Prefix check only: blocks naive write attempts, not a full SQL parser.
    if not query.strip().lower().startswith(_READ_ONLY_PREFIXES):
        return ("Error: only read-only queries are allowed "
                "(select, show, describe, with).")
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(query)
        columns = [col[0] for col in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return json.dumps(rows, default=str)
    except Exception as exc:  # surface DB error text to the LLM
        return f"Error executing query: {exc}"
    finally:
        if conn is not None:
            conn.close()


def get_schema() -> str:
    """List table names in the configured Hive database as JSON."""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES")
        tables = [row[0] for row in cursor.fetchall()]
        return json.dumps(tables, default=str)
    except Exception as exc:
        return f"Error retrieving schema: {exc}"
    finally:
        if conn is not None:
            conn.close()
