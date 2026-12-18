# SPDX-License-Identifier: MIT
"""SourceIntelligence — sourcing analysis published by TransparencIA.

Build: docker build --build-arg MCP_SERVER_FILE=source_intelligence_server.py .
"""
import os

from fastmcp import FastMCP

import transparencia_api as api

mcp = FastMCP("SourceIntelligence")


def _sources(i: dict) -> dict:
    return {
        "sourcing_quality": i.get("calidadFuentes"),
        "sourcing_comment": api.clean(i.get("calidadFuentesComentario")),
        "source_balance": i.get("equilibrioFuentes"),
    }


@mcp.tool()
def source_check(query: str, news_url: str = "", max_results: int = 5,
                 lang: str = "es") -> dict:
    """How well news articles already analysed by TransparencIA back their
    claims, plus a per-outlet summary of the returned articles.

    Returns per article: sourcing_quality (0-10) with its comment and
    source_balance (0-1). The outlets list averages stars and sourcing
    quality per outlet over the returned articles only.

    Args:
        query: words from the headline or topic (max 200 chars)
        news_url: optional article url to keep only that article (http/https,
            www., trailing slash and utm_* style parameters are ignored)
        max_results: 1-5
        lang: "es" or "en", language of the comments
    """
    res = api.as_result(query, lang, news_url, max_results, _sources)
    if "error" in res:
        return res
    try:
        items = api.search(query, lang, news_url)[:api.clamp_results(max_results)]
        outlets = {}
        for i in items:
            o = outlets.setdefault(i.get("source") or "unknown",
                                   {"articles": 0, "stars": [], "sourcing": []})
            o["articles"] += 1
            for k, f in (("stars", "stars"), ("sourcing", "calidadFuentes")):
                if isinstance(i.get(f), (int, float)):
                    o[k].append(i[f])
        avg = lambda v: round(sum(v) / len(v), 2) if v else None
        res["outlets"] = [{"outlet": name, "articles": o["articles"],
                           "avg_stars": avg(o["stars"]),
                           "avg_sourcing_quality": avg(o["sourcing"])}
                          for name, o in outlets.items()]
    except Exception as e:
        res["outlets_error"] = str(e)
    return res


@mcp.tool()
def sourceintelligence_health() -> dict:
    """Check that the node can reach TransparencIA."""
    return api.health("SourceIntelligence")


if __name__ == "__main__":
    mcp.run(transport=os.environ.get("MCP_TRANSPORT", "sse"),
            host="127.0.0.1", port=int(os.environ.get("MCP_PORT", "9000")))
