#!/bin/sh
set -e
if [ -n "${MCP_SERVER_SCRIPT}" ] && [ -f "/app/${MCP_SERVER_SCRIPT}" ]; then
    echo "[entrypoint] starting bundled MCP server ${MCP_SERVER_SCRIPT} on :${MCP_PORT}"
    python "/app/${MCP_SERVER_SCRIPT}" &
    trap 'kill -TERM $! 2>/dev/null || true' TERM INT
else
    echo "[entrypoint] no bundled server; using ${MCP_SERVER_URL}"
fi
exec python /app/server.py