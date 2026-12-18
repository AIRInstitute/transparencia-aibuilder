# SPDX-License-Identifier: MIT
"""JournalisticQualityScorer — quality scores published by TransparencIA.

Build: docker build --build-arg MCP_SERVER_FILE=journalistic_quality_scorer_server.py .
"""
import os

from fastmcp import FastMCP

import transparencia_api as api

mcp = FastMCP("JournalisticQualityScorer")

CRITERIA = {
    "accuracy": "veracidad",
    "originality": "originalidad",
    "relevance": "relevancia",
    "style": "estilo",
    "ethical_standards": "estandaresEticos",
}


def _scores(i: dict) -> dict:
    return {
        "stars": i.get("stars"),
        "total": i.get("total"),
        "criteria": {name: {"score": i.get(field),
                            "comment": api.clean(i.get(field + "Comentario"))}
                     for name, field in CRITERIA.items()},
    }


@mcp.tool()
def quality_score(query: str, news_url: str = "", max_results: int = 5,
                  lang: str = "es") -> dict:
    """Journalistic quality scores for news articles already analysed by
    TransparencIA.

    Returns per article: stars (0-5), total (0-100) and five criteria scored
    0-10 with a short justification each: accuracy, originality, relevance,
    style and ethical standards.

    Args:
        query: words from the headline or topic (max 200 chars)
        news_url: optional article url to keep only that article (http/https,
            www., trailing slash and utm_* style parameters are ignored)
        max_results: 1-5
        lang: "es" or "en", language of the comments
    """
    return api.as_result(query, lang, news_url, max_results, _scores)


@mcp.tool()
def journalisticqualityscorer_health() -> dict:
    """Check that the node can reach TransparencIA."""
    return api.health("JournalisticQualityScorer")


if __name__ == "__main__":
    mcp.run(transport=os.environ.get("MCP_TRANSPORT", "sse"),
            host="127.0.0.1", port=int(os.environ.get("MCP_PORT", "9000")))
