#!/bin/bash
cd "$(dirname "$0")"
export $(grep -v '^#' .env | xargs)
python3 restart.py service.py
python3 restart.py mcp_server.py
echo "started. memory page: http://127.0.0.1:18082/memory?key=$MCP_KEY"
