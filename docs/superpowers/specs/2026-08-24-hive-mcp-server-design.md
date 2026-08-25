# Apache Hive MCP Server — Design

**Date:** 2026-08-24
**Status:** Approved for planning

## Goal

A Model Context Protocol (MCP) server exposing Apache Hive to MCP clients (e.g.
Claude), with **feature parity** to the Cloudera Impala/Iceberg MCP server
(`github.com/cloudera/iceberg-mcp-server`). Same two tools, same structure,
Hive connection layer swapped in.

## Non-goals (YAGNI)

- No write/DDL/DML tooling — read-only guard is kept (parity with base).
- No connection pooling — one connection per call, closed in `finally` (parity).
- No metastore/lineage browsing — data-plane only via HiveServer2.

## Architecture

Mirrors the iceberg-mcp-server layout; only the connection layer changes.

```
hive-mcp-server/
├── pyproject.toml              # uv-managed; deps: fastmcp, impyla, python-dotenv, thrift_sasl
├── .python-version
├── .env.example                # documents all HIVE_* vars
├── README.md
├── LICENSE / NOTICE.txt        # Apache 2.0 (same as base)
└── src/hive_mcp_server/
    ├── __init__.py
    ├── server.py               # FastMCP instance + tool registration + main()
    └── tools/
        ├── __init__.py
        └── hive_tools.py        # get_db_connection(), execute_query(), get_schema()
```

## Client library

`impyla` (`from impala.dbapi import connect`) — the same library the base uses.
It speaks HiveServer2 across all target auth modes (NOSASL / PLAIN / LDAP /
GSSAPI-Kerberos), supports HTTP transport (Knox / CDW) and TLS. One dependency,
maximum structural parity. `thrift_sasl` is required for SASL/Kerberos paths.

## Tools

Thin wrappers in `server.py` delegate to `hive_tools.py`.

### `execute_query(query: str) -> str`
- Read-only guard: query (stripped, lowercased) must start with one of
  `select`, `show`, `describe`, `with`. Otherwise return an error string.
- Open connection → cursor.execute(query) → fetch rows → column names from
  `cursor.description` → serialize to JSON with `json.dumps(rows, default=str)`.
- On exception, return the exception text as a string (the LLM sees the DB error
  and can react — parity with base).
- Connection closed in `finally`.

### `get_schema() -> str`
- Run `SHOW TABLES` against the configured `HIVE_DATABASE`.
- Extract table names from the result rows, return as a JSON list.
- Same error handling / connection lifecycle as above.

## Connection & configuration

`get_db_connection()` reads all config from `HIVE_*` env vars (loaded via
`python-dotenv`) and passes them to `impala.dbapi.connect`.

| Env var | Purpose | Default |
|---|---|---|
| `HIVE_HOST` | HiveServer2 / Knox host | `localhost` |
| `HIVE_PORT` | port | `10000` |
| `HIVE_USER` | workload user (LDAP/PLAIN) | — |
| `HIVE_PASSWORD` | workload password | — |
| `HIVE_DATABASE` | database | `default` |
| `HIVE_AUTH_MECHANISM` | `NOSASL` / `PLAIN` / `LDAP` / `GSSAPI` | `PLAIN` |
| `HIVE_USE_HTTP_TRANSPORT` | HTTP transport (Knox/CDW) | `false` |
| `HIVE_HTTP_PATH` | HTTP path, e.g. `cliservice` | `cliservice` |
| `HIVE_USE_SSL` | TLS | `false` |
| `HIVE_KERBEROS_SERVICE_NAME` | service name for GSSAPI | `hive` |

Boolean vars are parsed case-insensitively (`"true"`/`"false"`).

**Deployment mapping:**
- **Local / standalone HiveServer2:** defaults (PLAIN or NOSASL, binary, no SSL).
- **CDP Public Cloud (Datahub/CDW behind Knox):** `HIVE_AUTH_MECHANISM=LDAP`,
  `HIVE_USE_HTTP_TRANSPORT=true`, `HIVE_USE_SSL=true`, `HIVE_HTTP_PATH=cliservice`,
  `HIVE_PORT=443`.
- **CDP Base / on-prem Kerberos:** `HIVE_AUTH_MECHANISM=GSSAPI`,
  `HIVE_KERBEROS_SERVICE_NAME=hive`, TLS as configured.

`MCP_TRANSPORT` env var selects the MCP transport: `stdio` (default) / `http` /
`sse` — same as base.

## Error handling

- Each tool wraps its body in try/except and returns the exception string.
- `finally` block closes the connection if it was opened.
- No stack traces leaked beyond the exception message.

## Testing

Unit tests with `impala.dbapi.connect` **mocked** (no live Hive required):

1. Read-only guard rejects `DROP`, `INSERT`, `UPDATE`, `DELETE` with an error
   string; accepts `SELECT`/`SHOW`/`DESCRIBE`/`WITH`.
2. `execute_query` serializes fetched rows (with column names) to JSON.
3. `get_schema` parses `SHOW TABLES` output into a JSON list.
4. `get_db_connection` passes correct kwargs for three param sets:
   PLAIN (local), HTTP+SSL+LDAP (CDP Public Cloud), GSSAPI (Base/Kerberos).
5. Connection is closed on both success and exception paths.

Plus a README smoke-test note: run against a local HiveServer2 container and
call both tools from an MCP client (or `fastmcp` dev inspector).

## Open questions

None outstanding.
