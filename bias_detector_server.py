# SPDX-License-Identifier: MIT
"""BiasDetector — bias and framing analysis published by TransparencIA.

Build: docker build --build-arg MCP_SERVER_FILE=bias_detector_server.py .
"""
import os

from fastmcp import FastMCP

import transparencia_api as api

mcp = FastMCP("BiasDetector")


@mcp.tool()
def bias_check(query: str, news_url: str = "", max_results: int = 5,
               lang: str = "es") -> dict:
    """Bias and framing analysis for news articles already analysed by
    TransparencIA.

    Returns per article: orientation label with its comment, orientation_score
    (-1 far left, 0 centre, +1 far right) and its uncertainty (standard error
    across raters), impartiality (0-10) with its comment, loaded_language
    (0 descriptive, 1 constantly value-laden) and source_balance (0 one side
    only, 1 several sides with equal space).

    Args:
        query: words from the headline or topic (max 200 chars)
        news_url: optional article url to keep only that article (http/https,
            www., trailing slash and utm_* style parameters are ignored)
        max_results: 1-5
        lang: "es" or "en", language of the comments
    """
    return api.as_result(query, lang, news_url, max_results, lambda i: {
        "orientation": i.get("orientacion"),
        "orientation_comment": api.clean(i.get("orientacionComentario")),
        "orientation_score": i.get("orientacionPuntuacion"),
        "orientation_uncertainty": i.get("orientacionIncertidumbre"),
        "impartiality": i.get("imparcialidad"),
        "impartiality_comment": api.clean(i.get("imparcialidadComentario")),
        "loaded_language": i.get("lenguajeCargado"),
        "source_balance": i.get("equilibrioFuentes"),
    })


@mcp.tool()
def biasdetector_health() -> dict:
    """Check that the node can reach TransparencIA."""
    return api.health("BiasDetector")


if __name__ == "__main__":
    mcp.run(transport=os.environ.get("MCP_TRANSPORT", "sse"),
            host="127.0.0.1", port=int(os.environ.get("MCP_PORT", "9000")))
