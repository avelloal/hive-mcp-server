# Using the Hive MCP Server with Cloudera AI Agent Studio

Agent Studio registers MCP servers with the same JSON format as Claude Desktop,
runs them **locally over stdio**, and launches Python servers with
[`uvx`](https://docs.astral.sh/uv/guides/tools/). This directory provides a
ready-to-paste registration config.

> Reference: Agent Studio MCP Integration Guide —
> [`cloudera/CAI_STUDIO_AGENT` › docs/user_guide/mcp.md](https://github.com/cloudera/CAI_STUDIO_AGENT/blob/main/docs/user_guide/mcp.md)

## Register the server

1. In Agent Studio, open **Tools Catalog → MCP Servers → Register**.
2. Paste the contents of [`mcp-config.json`](./mcp-config.json).
3. (Optional) upload an icon, then click **Register**.

`uvx` builds and runs the package straight from GitHub — nothing needs to be
published to PyPI. The `hive-mcp-server` entry point is defined in the project's
`pyproject.toml`.

```json
{
    "mcpServers": {
        "Hive": {
            "command": "uvx",
            "args": ["--from", "git+https://github.com/avelloal/hive-mcp-server@v0.1.0", "hive-mcp-server"],
            "env": { "...": "see mcp-config.json" }
        }
    }
}
```

## Environment variables

**Agent Studio does not store env-var values at registration** (for security).
The values in `mcp-config.json` are placeholders — Agent Studio prompts you for
the real values when you **add the server to a workflow**. Fill in:

| Variable | What to enter |
|---|---|
| `HIVE_HOST` | CDW Virtual Warehouse coordinator hostname (`*.dw.cloudera.site`) |
| `HIVE_USER` / `HIVE_PASSWORD` | your CDP **workload** username and password |
| `HIVE_DATABASE` | database to query (default `default`) |

The remaining variables (`HIVE_PORT=443`, `HIVE_AUTH_MECHANISM=LDAP`,
`HIVE_USE_HTTP_TRANSPORT=true`, `HIVE_HTTP_PATH=cliservice`, `HIVE_USE_SSL=true`)
are the standard **CDP Public Cloud / CDW** preset and normally stay as-is. For
other Hive targets, adjust these per the connection table in the
[project README](../../README.md#configuration).

Do **not** set `MCP_TRANSPORT` — Agent Studio requires stdio, which is the
server's default.

## Available tools

Once registered, Agent Studio discovers two tools you can attach to agents:

- **`execute_query(query)`** — run a read-only SQL query (SELECT/SHOW/DESCRIBE/WITH); returns JSON.
- **`get_schema()`** — list tables in the configured database.

## Notes and limitations

- **stdio only.** Agent Studio does not yet support HTTP/SSE MCP servers, so the
  server runs as a local `uvx` process inside the Agent Studio runtime. The
  Hive endpoint itself is remote (reached over the network); only the MCP
  process is local.
- **Kerberos (CDP Base / GSSAPI)** is not practical through the `uvx`/stdio path
  without a mounted keytab and ticket in the runtime — prefer the LDAP-over-HTTPS
  (CDW) preset above when driving from Agent Studio.
- **Reproducibility.** The config pins the `v0.1.0` tag
  (`git+https://github.com/avelloal/hive-mcp-server@v0.1.0`) so `uvx` runs a fixed
  release. To track the latest instead, drop the `@v0.1.0` suffix; to move to a
  newer release, bump the tag.
