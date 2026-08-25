# Apache Hive MCP Server Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an MCP server exposing Apache Hive with feature parity to the Cloudera Impala/Iceberg MCP server — two tools (`execute_query`, `get_schema`) over HiveServer2.

**Architecture:** FastMCP server (`server.py`) registers two thin tool wrappers that delegate to `tools/hive_tools.py`. That module builds a HiveServer2 connection from `HIVE_*` env vars via `impyla` (`impala.dbapi.connect`) and runs read-only queries, returning JSON. One connection per call, closed in `finally`.

**Tech Stack:** Python ≥3.10, `uv` package manager, `fastmcp`, `impyla`, `thrift_sasl`, `python-dotenv`; `pytest` for tests.

## Global Constraints

- Package layout: `src/hive_mcp_server/` (src layout), tests in `tests/`.
- Client library is `impyla` — import `from impala.dbapi import connect`. No `pyhive`.
- Read-only guard in `execute_query`: query (stripped, lowercased) must start with `select`, `show`, `describe`, or `with`; otherwise return an error string.
- All config via `HIVE_*` env vars (see spec table). Booleans parsed case-insensitively (`"true"`/`"false"`).
- Errors are returned as strings (never raised out of a tool). Connections closed in `finally`.
- MCP transport chosen by `MCP_TRANSPORT` env var: `stdio` (default) / `http` / `sse`.
- License: Apache 2.0 (match base repo).

---

### Task 1: Scaffold project + `get_db_connection()`

**Files:**
- Create: `pyproject.toml`
- Create: `.python-version`
- Create: `src/hive_mcp_server/__init__.py` (empty)
- Create: `src/hive_mcp_server/tools/__init__.py` (empty)
- Create: `src/hive_mcp_server/tools/hive_tools.py`
- Test: `tests/test_connection.py`

**Interfaces:**
- Consumes: nothing (first task).
- Produces:
  - `hive_tools.get_db_connection()` → an open DB-API connection (calls `connect(...)` from `impala.dbapi`).
  - `hive_tools._env_bool(name: str, default: bool) -> bool` (module-internal helper).

- [ ] **Step 1: Create project files**

`pyproject.toml`:
```toml
[project]
name = "hive-mcp-server"
version = "0.1.0"
description = "MCP server for Apache Hive (HiveServer2), parity with the Cloudera Impala MCP server"
requires-python = ">=3.10"
dependencies = [
    "fastmcp",
    "impyla",
    "thrift_sasl",
    "python-dotenv",
]

[project.scripts]
hive-mcp-server = "hive_mcp_server.server:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/hive_mcp_server"]

[dependency-groups]
dev = ["pytest"]
```

`.python-version`:
```
3.11
```

Create the two empty `__init__.py` files.

- [ ] **Step 2: Write the failing test**

`tests/test_connection.py`:
```python
from unittest.mock import patch
import hive_mcp_server.tools.hive_tools as ht


def _connect_kwargs(env, monkeypatch):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    with patch.object(ht, "connect") as mock_connect:
        ht.get_db_connection()
    return mock_connect.call_args.kwargs


def test_plain_local_connection(monkeypatch):
    kwargs = _connect_kwargs(
        {"HIVE_HOST": "hs2.local", "HIVE_PORT": "10000",
         "HIVE_AUTH_MECHANISM": "PLAIN", "HIVE_DATABASE": "default"},
        monkeypatch,
    )
    assert kwargs["host"] == "hs2.local"
    assert kwargs["port"] == 10000
    assert kwargs["auth_mechanism"] == "PLAIN"
    assert kwargs["database"] == "default"
    assert kwargs["use_http_transport"] is False
    assert kwargs["use_ssl"] is False


def test_cdp_public_cloud_connection(monkeypatch):
    kwargs = _connect_kwargs(
        {"HIVE_HOST": "knox.cdp", "HIVE_PORT": "443",
         "HIVE_AUTH_MECHANISM": "LDAP", "HIVE_USER": "wl",
         "HIVE_PASSWORD": "pw", "HIVE_USE_HTTP_TRANSPORT": "true",
         "HIVE_USE_SSL": "true", "HIVE_HTTP_PATH": "cliservice"},
        monkeypatch,
    )
    assert kwargs["auth_mechanism"] == "LDAP"
    assert kwargs["use_http_transport"] is True
    assert kwargs["use_ssl"] is True
    assert kwargs["http_path"] == "cliservice"
    assert kwargs["user"] == "wl"
    assert kwargs["password"] == "pw"


def test_kerberos_connection(monkeypatch):
    kwargs = _connect_kwargs(
        {"HIVE_HOST": "hs2.base", "HIVE_AUTH_MECHANISM": "GSSAPI",
         "HIVE_KERBEROS_SERVICE_NAME": "hive"},
        monkeypatch,
    )
    assert kwargs["auth_mechanism"] == "GSSAPI"
    assert kwargs["kerberos_service_name"] == "hive"
```

- [ ] **Step 3: Run test to verify it fails**

Run: `uv run pytest tests/test_connection.py -v`
Expected: FAIL — `AttributeError`/`ImportError` (`hive_tools` has no `connect`/`get_db_connection`).

- [ ] **Step 4: Write minimal implementation**

`src/hive_mcp_server/tools/hive_tools.py`:
```python
import os
import json

from impala.dbapi import connect


def _env_bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() == "true"


def get_db_connection():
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
```

- [ ] **Step 5: Run test to verify it passes**

Run: `uv run pytest tests/test_connection.py -v`
Expected: PASS (3 tests).

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml .python-version src/hive_mcp_server tests/test_connection.py uv.lock
git commit -m "feat: scaffold project and Hive connection builder"
```

---

### Task 2: `execute_query()` — read-only guard + JSON serialization

**Files:**
- Modify: `src/hive_mcp_server/tools/hive_tools.py`
- Test: `tests/test_execute_query.py`

**Interfaces:**
- Consumes: `get_db_connection()` from Task 1.
- Produces: `hive_tools.execute_query(query: str) -> str` — JSON array of row objects (column-name keyed), or an error string.

- [ ] **Step 1: Write the failing test**

`tests/test_execute_query.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_execute_query.py -v`
Expected: FAIL — `execute_query` not defined.

- [ ] **Step 3: Write minimal implementation**

Append to `src/hive_mcp_server/tools/hive_tools.py`:
```python
_READ_ONLY_PREFIXES = ("select", "show", "describe", "with")


def execute_query(query: str) -> str:
    """Execute a read-only SQL query on Hive and return results as JSON."""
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_execute_query.py -v`
Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
git add src/hive_mcp_server/tools/hive_tools.py tests/test_execute_query.py
git commit -m "feat: add execute_query with read-only guard and JSON output"
```

---

### Task 3: `get_schema()` — list tables

**Files:**
- Modify: `src/hive_mcp_server/tools/hive_tools.py`
- Test: `tests/test_get_schema.py`

**Interfaces:**
- Consumes: `get_db_connection()` from Task 1.
- Produces: `hive_tools.get_schema() -> str` — JSON array of table-name strings, or an error string.

- [ ] **Step 1: Write the failing test**

`tests/test_get_schema.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_get_schema.py -v`
Expected: FAIL — `get_schema` not defined.

- [ ] **Step 3: Write minimal implementation**

Append to `src/hive_mcp_server/tools/hive_tools.py`:
```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_get_schema.py -v`
Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add src/hive_mcp_server/tools/hive_tools.py tests/test_get_schema.py
git commit -m "feat: add get_schema listing tables via SHOW TABLES"
```

---

### Task 4: FastMCP server wiring + docs

**Files:**
- Create: `src/hive_mcp_server/server.py`
- Create: `.env.example`
- Create: `README.md`
- Create: `LICENSE`
- Create: `NOTICE.txt`
- Test: `tests/test_server.py`

**Interfaces:**
- Consumes: `execute_query`, `get_schema` from `hive_tools`.
- Produces: `server.mcp` (FastMCP instance), `server.main()` (entrypoint).

- [ ] **Step 1: Write the failing test**

`tests/test_server.py`:
```python
import hive_mcp_server.server as srv


def test_server_exposes_both_tools():
    # FastMCP registers tools on the instance; both must be present.
    tools = srv.mcp._tool_manager._tools
    assert "execute_query" in tools
    assert "get_schema" in tools


def test_main_defaults_to_stdio(monkeypatch):
    monkeypatch.delenv("MCP_TRANSPORT", raising=False)
    called = {}
    monkeypatch.setattr(srv.mcp, "run", lambda transport: called.setdefault("t", transport))
    srv.main()
    assert called["t"] == "stdio"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_server.py -v`
Expected: FAIL — `hive_mcp_server.server` module does not exist.

- [ ] **Step 3: Write minimal implementation**

`src/hive_mcp_server/server.py`:
```python
import os

from fastmcp import FastMCP
from dotenv import load_dotenv

load_dotenv()

from hive_mcp_server.tools import hive_tools

mcp = FastMCP(name="Apache Hive MCP Server")


@mcp.tool()
def execute_query(query: str) -> str:
    """Execute a read-only SQL query on Hive and return results as JSON."""
    return hive_tools.execute_query(query)


@mcp.tool()
def get_schema() -> str:
    """List the table names in the current Hive database."""
    return hive_tools.get_schema()


def main():
    transport = os.getenv("MCP_TRANSPORT", "stdio")
    print(f"Starting Apache Hive MCP Server via transport: {transport}")
    mcp.run(transport=transport)


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_server.py -v`
Expected: PASS (2 tests).

Note: if the FastMCP version exposes tools under a different private attribute, adjust `test_server_exposes_both_tools` to call `await mcp.get_tools()` in an async test. Verify the attribute with `uv run python -c "from hive_mcp_server import server; print(server.mcp._tool_manager._tools.keys())"` before finalizing.

- [ ] **Step 5: Write `.env.example`, `README.md`, license files**

`.env.example`:
```bash
# --- Hive connection ---
HIVE_HOST=localhost
HIVE_PORT=10000
HIVE_DATABASE=default
HIVE_USER=
HIVE_PASSWORD=
# NOSASL | PLAIN | LDAP | GSSAPI
HIVE_AUTH_MECHANISM=PLAIN
HIVE_USE_HTTP_TRANSPORT=false
HIVE_HTTP_PATH=cliservice
HIVE_USE_SSL=false
HIVE_KERBEROS_SERVICE_NAME=hive

# --- MCP transport: stdio | http | sse ---
MCP_TRANSPORT=stdio
```

`README.md` — include: overview, the two tools, the `HIVE_*` env var table (copy from spec), the three deployment presets (local / CDP Public Cloud / CDP Base Kerberos), how to run (`uv run hive-mcp-server`), and a smoke-test note: start a local HiveServer2 container, set env vars, run the server, and call both tools from an MCP client or the `fastmcp` dev inspector.

`LICENSE`: Apache License 2.0 full text.
`NOTICE.txt`: one line — `Apache Hive MCP Server` copyright notice.

- [ ] **Step 6: Run the full suite + import check**

Run: `uv run pytest -v && uv run python -c "import hive_mcp_server.server"`
Expected: all tests PASS, import succeeds.

- [ ] **Step 7: Commit**

```bash
git add src/hive_mcp_server/server.py tests/test_server.py .env.example README.md LICENSE NOTICE.txt
git commit -m "feat: FastMCP server wiring, config docs, and license"
```

---

## Self-Review

**Spec coverage:**
- Structure/layout → Task 1 (scaffold) + Task 4 (server, docs). ✓
- `impyla` client, `HIVE_*` connection, three auth presets → Task 1. ✓
- `execute_query` read-only guard + JSON (column-keyed) → Task 2. ✓
- `get_schema` via `SHOW TABLES` → Task 3. ✓
- Error-as-string + `finally` close → Tasks 2 & 3. ✓
- FastMCP wiring + `MCP_TRANSPORT` → Task 4. ✓
- Tests: guard, serialization, schema parse, 3 connection param sets, close-on-success/error → Tasks 1–4. ✓
- README smoke-test note, Apache 2.0 license → Task 4. ✓

**Placeholder scan:** README content is described rather than shown (license full text, prose sections) — acceptable as these are boilerplate/prose, not code logic. All code steps contain complete code. No TBD/TODO in logic.

**Type consistency:** `get_db_connection`, `execute_query(query: str) -> str`, `get_schema() -> str`, `_env_bool`, `mcp`, `main` used consistently across tasks. Row serialization is column-keyed dicts in both the spec deviation note and Task 2. ✓
