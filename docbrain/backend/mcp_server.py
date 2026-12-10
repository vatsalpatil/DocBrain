"""Local MCP server (stdio) for Claude Desktop and other clients. The same tools are also served over HTTP at /mcp by the web app.
Run: python mcp_server.py"""
from app.mcp_tools import mcp

if __name__ == "__main__":
    mcp.run()
