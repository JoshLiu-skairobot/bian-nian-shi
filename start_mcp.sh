#!/bin/bash
# Start OpenViking MCP Server
# Run this before using Claude Code with OpenViking integration

cd "$(dirname "$0")"
echo "Starting OpenViking MCP Server on http://127.0.0.1:2033/mcp ..."
uv run python mcp_server.py --config ./ov.conf --data ./data --port 2033
