# SPDX-License-Identifier: MIT
"""ClickbaitDetector — headline analysis published by TransparencIA.

Build: docker build --build-arg MCP_SERVER_FILE=clickbait_detector_server.py .
"""
import os

from fastmcp import FastMCP

import transparencia_api as api

mcp = FastMCP("ClickbaitDetector")


@mcp.tool()
def clickbait_check(query: str, news_url: str = "", max_results: int = 5,
                    lang: str = "es") -> dict:
    """Clickbait verdict for news articles already analysed by TransparencIA.

    Returns per article: clickbait (true/false), reveal (what the headline
    withholds, if anything), headline_score (0-10, higher is a more faithful
    headline) with its comment, and sensationalism (0 sober, 1 alarmist).

    Args:
        query: words from the headline or topic (max 200 chars)
        news_url: optional article url to keep only that article (http/https,
            www., trailing slash and utm_* style parameters are ignored)
        max_results: 1-5
        lang: "es" or "en", language of the comments
    """
    return api.as_result(query, lang, news_url, max_results, lambda i: {
        "clickbait": i.get("clickbait"),
        "reveal": api.clean(i.get("reveal")),
        "headline_score": i.get("titular"),
        "headline_comment": api.clean(i.get("titularComentario")),
        "sensationalism": i.get("sensacionalismo"),
    })


@mcp.tool()
def clickbaitdetector_health() -> dict:
    """Check that the node can reach TransparencIA."""
    return api.health("ClickbaitDetector")


if __name__ == "__main__":
    mcp.run(transport=os.environ.get("MCP_TRANSPORT", "sse"),
            host="127.0.0.1", port=int(os.environ.get("MCP_PORT", "9000")))
