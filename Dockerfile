# SPDX-License-Identifier: Apache-2.0
# TransparencIA tool node for AI Builder, derived from the AI Builder generic
# MCP tool-node template (mcp_tool_nodes/arxiv, Apache-2.0). Changed by AIR
# Institute: pinned base image, shared client file, image labels and a
# non-root user.
# One image per module:
#   docker build --build-arg MCP_SERVER_FILE=clickbait_detector_server.py -t transparencia-aibuilder-clickbait-detector .
# Base image pinned by digest; Dependabot proposes updates.
FROM python:3.14-slim@sha256:03d49e06b761277805c529646a538515c22d7b1e2240fc62b704b0e027a2ae2e
LABEL org.opencontainers.image.source="https://github.com/AIRInstitute/transparencia-aibuilder" \
      org.opencontainers.image.vendor="AIR Institute" \
      org.opencontainers.image.licenses="MIT AND Apache-2.0"
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY tool.proto server.py entrypoint.sh transparencia_api.py ./
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. tool.proto \
    && chmod +x entrypoint.sh

# Which MCP server script to bundle, kept under its own filename.
ARG MCP_SERVER_FILE=""
ENV MCP_SERVER_SCRIPT=${MCP_SERVER_FILE}
COPY ${MCP_SERVER_FILE:-requirements.txt} /app/
# The code stays owned by root and read-only for the runtime user.
RUN useradd --create-home --uid 10001 node
USER node
EXPOSE 8061
ENV GRPC_PORT=8061 MCP_PORT=9000 MCP_TRANSPORT=sse MCP_SERVER_URL=http://127.0.0.1:9000/sse
CMD ["./entrypoint.sh"]
