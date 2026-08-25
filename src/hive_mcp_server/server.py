import os
import sys

from dotenv import load_dotenv
from fastmcp import FastMCP

# Load .env before importing hive_tools so HIVE_* vars are set at module import.
load_dotenv()

from hive_mcp_server.tools import hive_tools  # noqa: E402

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
    print(f"Starting Apache Hive MCP Server via transport: {transport}", file=sys.stderr)
    mcp.run(transport=transport)


if __name__ == "__main__":
    main()
