# SPDX-License-Identifier: MIT
"""Calls every tool through an in-memory MCP client against the live site.

    python tests/test_tools.py
"""
import asyncio
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastmcp import Client  # noqa: E402

CASES = {
    "news_extractor_server": ("search_news", {"query": "jubilación reversible", "max_results": 2}),
    "clickbait_detector_server": ("clickbait_check", {"query": "jubilación reversible", "max_results": 2}),
    "journalistic_quality_scorer_server": ("quality_score", {"query": "jubilación reversible", "max_results": 2}),
    "bias_detector_server": ("bias_check", {"query": "jubilación reversible", "max_results": 2}),
    "source_intelligence_server": ("source_check", {"query": "jubilación reversible", "max_results": 2}),
}


def payload(res):
    data = getattr(res, "structured_content", None) or getattr(res, "data", None)
    if data is None:
        data = json.loads(res.content[0].text)
    return data


async def main():
    failed = 0
    for mod, (tool, args) in CASES.items():
        server = importlib.import_module(mod).mcp
        async with Client(server) as c:
            names = sorted(t.name for t in await c.list_tools())
            out = payload(await c.call_tool(tool, args))
            health = payload(await c.call_tool(next(n for n in names if n.endswith("_health")), {}))
            ok = "error" not in out and out.get("count", 0) >= 1 and health.get("ok")
            failed += not ok
            print(f"{'OK ' if ok else 'FAIL'} {mod}: tools={names} count={out.get('count')} health={health.get('ok')}")
            print("     ", json.dumps(out.get("results", [out])[0], ensure_ascii=False)[:300])
            if mod == "source_intelligence_server":
                print("      outlets:", out.get("outlets"))
    # bad input must come back as a dict, never an exception
    server = importlib.import_module("bias_detector_server").mcp
    async with Client(server) as c:
        empty = payload(await c.call_tool("bias_check", {"query": "   "}))
        print("empty query ->", empty)
        failed += "error" not in empty
    return failed


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
