# SPDX-License-Identifier: MIT
"""End-to-end check of one node through the gRPC tunnel, as AI Builder uses it.

Starts the bundled MCP server and server.py locally, then speaks MCP over
McpUplink/McpDownlink: initialize, tools/list and one tools/call.

    python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. tool.proto
    python tests/e2e_grpc.py bias_detector_server.py bias_check

Against a running container instead (docker run -p 8061:8061 ...):
    python tests/e2e_grpc.py bias_detector_server.py bias_check --container
"""
import asyncio
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import grpc  # noqa: E402
import tool_pb2 as pb  # noqa: E402
import tool_pb2_grpc as pb_grpc  # noqa: E402

CONTAINER = "--container" in sys.argv
ARGS = [a for a in sys.argv[1:] if a != "--container"]
SERVER_FILE = ARGS[0] if ARGS else "bias_detector_server.py"
TOOL = ARGS[1] if len(ARGS) > 1 else "bias_check"


async def main() -> int:
    mcp_port = os.environ.get("E2E_MCP_PORT", "9000")  # change it if 9000 is taken
    env = dict(os.environ, MCP_PORT=mcp_port, MCP_TRANSPORT="sse", GRPC_PORT="8061",
               MCP_SERVER_URL=f"http://127.0.0.1:{mcp_port}/sse")
    procs = [] if CONTAINER else [
        subprocess.Popen([sys.executable, SERVER_FILE], cwd=ROOT, env=env),
        subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)]
    try:
        await asyncio.sleep(6)
        async with grpc.aio.insecure_channel("127.0.0.1:8061") as ch:
            stub = pb_grpc.McpToolNodeStub(ch)
            inbox: asyncio.Queue = asyncio.Queue()
            outbox: asyncio.Queue = asyncio.Queue()

            async def read_down():
                async for e in stub.McpDownlink(pb.Empty()):
                    await inbox.put(e)

            async def up_stream():
                while (m := await outbox.get()) is not None:
                    yield m

            reader = asyncio.create_task(read_down())
            hello = await asyncio.wait_for(inbox.get(), 10)
            sid = hello.session_id
            uplink = stub.McpUplink(up_stream())

            async def send(msg):
                await outbox.put(pb.McpEnvelope(session_id=sid, jsonrpc=json.dumps(msg).encode()))

            async def reply(i):
                while True:
                    m = json.loads((await asyncio.wait_for(inbox.get(), 40)).jsonrpc)
                    if m.get("id") == i:
                        return m

            await send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-06-18", "capabilities": {},
                "clientInfo": {"name": "e2e", "version": "0"}}})
            init = await reply(1)
            print("server:", init["result"]["serverInfo"])
            await send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            await send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            tools = [t["name"] for t in (await reply(2))["result"]["tools"]]
            print("tools:", tools)
            await send({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
                "name": TOOL, "arguments": {"query": "jubilación reversible", "max_results": 1}}})
            res = (await reply(3))["result"]
            text = res["content"][0]["text"]
            print("call:", text[:400])
            await outbox.put(None)
            ack = await asyncio.wait_for(uplink, 10)
            print("ack:", ack.closed, ack.messages_relayed)
            reader.cancel()
            return 0 if '"count":1' in text.replace(" ", "") and not res.get("isError") else 1
    finally:
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
