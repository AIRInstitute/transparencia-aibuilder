"""AI-Builder MCP tool node — final version.

A transparent tunnel between the platform's split gRPC streams and any
spec-compliant MCP server. This file never changes per capability: a
weather node, places node, or third-party MCP server node are all this
image with a different MCP_SERVER_URL (sidecar or remote).

Session pairing is by STREAM LIFECYCLE, never by payload inspection:
  - McpUplink opening  == MCP session opens to the server
  - McpUplink closing  == MCP session closes
  - McpDownlink        == persistent subscriber draining the session's
                          server->client outbox (a queue, so replies that
                          arrive before the subscriber attaches are kept)

Environment:
  MCP_SERVER_URL  streamable-HTTP endpoint (default http://127.0.0.1:9000/mcp)
  GRPC_PORT       platform port (default 8061)
"""

import asyncio
import json
import logging
import os
import uuid

import grpc
# from mcp.client.streamable_http import streamablehttp_client
from mcp.client.sse import sse_client
from mcp.shared.message import SessionMessage
from mcp.types import JSONRPCMessage
from pydantic import TypeAdapter
_JSONRPC = TypeAdapter(JSONRPCMessage)

import tool_pb2 as pb
import tool_pb2_grpc as pb_grpc

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                    format="%(asctime)s [%(levelname)s] tool-node: %(message)s")
log = logging.getLogger(__name__)

MCP_SERVER_URL = os.environ.get("MCP_SERVER_URL", "http://127.0.0.1:9000/mcp")
GRPC_PORT = int(os.environ.get("GRPC_PORT", "8061"))


class SessionBroker:
    """At most one live MCP session; reunites the two half-streams."""

    def __init__(self, url: str):
        self.url = url
        self.outbox: asyncio.Queue = asyncio.Queue()
        self._to_server = None
        self._ready = asyncio.Event()
        self._task = None
        self.session_id = uuid.uuid4().hex   # unique per tool node

    async def _run(self):
        """Connect with retries: the bundled MCP server (uvicorn sidecar)
        may still be booting when the orchestrator attaches."""
        deadline = asyncio.get_running_loop().time() + 30
        attempt = 0
        try:
            while True:
                attempt += 1
                try:
                    # async with streamablehttp_client(self.url) as (read, write, _):
                    async with sse_client(self.url) as (read, write):
                        self._to_server = write
                        self._ready.set()
                        async for item in read:
                            if isinstance(item, Exception):
                                log.warning("dropping transport exception: %r", item)
                                continue
                            payload = item.message.model_dump_json(
                                by_alias=True, exclude_none=True).encode()
                            self.outbox.put_nowait(
                                pb.McpEnvelope(session_id=self.session_id,
                                               jsonrpc=payload))
                    return
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    if self._ready.is_set() or \
                            asyncio.get_running_loop().time() >= deadline:
                        log.error("MCP connection to %s failed",
                                  self.url, exc_info=True)
                        return
                    log.info("MCP server at %s not ready (attempt %d: %s); "
                             "retrying...", self.url, attempt, e)
                    await asyncio.sleep(1)
        finally:
            self._to_server = None
            self._ready.clear()

    async def open(self):
        self._task = asyncio.create_task(self._run())
        await asyncio.wait_for(self._ready.wait(), timeout=30)
        log.info("MCP session opened -> %s", self.url)

    async def close(self):
        if self._task:
            self._task.cancel()
            self._task = None
        log.info("MCP session closed")

    async def send(self, env: pb.McpEnvelope):
        # Our own session_id is authoritative (set at init); the connector
        # echoes it on inbound messages for routing, but we never overwrite.
        if self._to_server is None:
            log.warning("session not open; dropping a relayed message")
            return
        msg = _JSONRPC.validate_json(env.jsonrpc)
        try:
            await self._to_server.send(SessionMessage(msg))
        except Exception as e:
            log.warning("send failed (session likely closed): %s", e)


class McpToolNode(pb_grpc.McpToolNodeServicer):
    def __init__(self, url: str):
        self.broker = SessionBroker(url)

    async def McpUplink(self, request_iterator, context):
        log.info("McpUplink opened (session begins)")
        await self.broker.open()
        my_sid = self.broker.session_id
        relayed = skipped = 0
        try:
            async for envelope in request_iterator:
                # The connector's McpClientOut is broadcast to every tool node.
                # Only handle envelopes addressed to THIS node's session; drop
                # the rest (they belong to a sibling tool node). Envelopes with
                # no session_id (e.g. very first initialize before the id is
                # learned) are accepted.
                sid = envelope.session_id
                if sid and sid != my_sid:
                    skipped += 1
                    continue
                await self.broker.send(envelope)
                relayed += 1
        finally:
            await self.broker.close()
            log.info("McpUplink closed (session ends, %d relayed, %d skipped)",
                     relayed, skipped)
        return pb.UplinkAck(closed=True, messages_relayed=relayed)

    # Spec-legal MCP logging notification, emitted once on Downlink open.
    # The orchestrator invokes downstream RPCs lazily on first message, but
    # MCP's client speaks first (initialize) from inside McpChannel — which
    # itself only starts on first message. This hello breaks that deadlock;
    # the host's ClientSession logs and ignores it.
    HELLO = json.dumps({
        "jsonrpc": "2.0",
        "method": "notifications/message",
        "params": {"level": "info", "logger": "mcp-tool-node",
                   "data": "hello: priming pipeline flow"},
    }).encode()

    async def McpDownlink(self, request, context):
        log.info("McpDownlink opened (subscriber attached)")
        yield pb.McpEnvelope(session_id=self.broker.session_id, jsonrpc=self.HELLO)
        log.info("hello notification emitted (primes orchestrator flow)")
        try:
            while True:
                try:
                    env = await asyncio.wait_for(self.broker.outbox.get(),
                                                 timeout=1.0)
                except asyncio.TimeoutError:
                    if context.cancelled():
                        break
                    continue
                yield env
        finally:
            log.info("McpDownlink closed")


async def serve():
    server = grpc.aio.server()
    pb_grpc.add_McpToolNodeServicer_to_server(
        McpToolNode(MCP_SERVER_URL), server)
    server.add_insecure_port(f"[::]:{GRPC_PORT}")
    await server.start()
    log.info("McpToolNode on :%d -> %s", GRPC_PORT, MCP_SERVER_URL)
    await server.wait_for_termination()


if __name__ == "__main__":
    asyncio.run(serve())