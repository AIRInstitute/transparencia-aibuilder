# SPDX-License-Identifier: MIT
"""NewsExtractor — finds news articles analysed by TransparencIA.

Build: docker build --build-arg MCP_SERVER_FILE=news_extractor_server.py .
"""
import os

from fastmcp import FastMCP

import transparencia_api as api

mcp = FastMCP("NewsExtractor")


@mcp.tool()
def search_news(query: str, max_results: int = 5, lang: str = "es") -> dict:
    """Find news articles (mostly Spanish press) that TransparencIA has already
    analysed, by words in the headline, author or body.

    Use this first to identify an article; the other TransparencIA tools take
    the same query (and optionally the article url) to return its scores.

    Args:
        query: words to look for, e.g. "jubilación reversible" (max 200 chars)
        max_results: 1-5
        lang: "es" or "en", language of the returned summaries
    """
    return api.as_result(query, lang, "", max_results, lambda i: {
        "category": i.get("category"),
        "language": i.get("idioma"),
        "summary": api.clean(i.get("resumen")),
    })


@mcp.tool()
def newsextractor_health() -> dict:
    """Check that the node can reach TransparencIA."""
    return api.health("NewsExtractor")


if __name__ == "__main__":
    mcp.run(transport=os.environ.get("MCP_TRANSPORT", "sse"),
            host="127.0.0.1", port=int(os.environ.get("MCP_PORT", "9000")))
