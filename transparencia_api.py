# SPDX-License-Identifier: MIT
"""Read-only client for TransparencIA's public search endpoint.

Shared by the five tool nodes. It only reads analyses that TransparencIA has
already published on https://transparencia-aiod.air-institute.com: it never
sends text to be analysed and holds no key.
"""

import os
import time

API_URL = os.environ.get(
    "TRANSPARENCIA_API_URL",
    "https://transparencia-aiod.air-institute.com/api/search")
TIMEOUT_S = 10
ATTEMPTS = 3
BACKOFF_S = (1, 3)
RETRY_STATUS = (429, 502, 503, 504)
MAX_QUERY_CHARS = 200
MAX_RESULTS = 5
LANGS = ("es", "en")
CACHE_TTL_S = 60
USER_AGENT = "transparencia-aibuilder-node/0.1"

NOTE = ("Values come from analyses already published by TransparencIA. "
        "Scores and comments are AI-generated (see ai_generated_analysis) and "
        "should be presented as such. This node does not analyse new "
        "articles; if nothing matches, say so instead of estimating. "
        "A null field was not assessed for that article.")

_cache: dict = {}


def clamp_results(n) -> int:
    try:
        return max(1, min(int(n), MAX_RESULTS))
    except (TypeError, ValueError):
        return MAX_RESULTS


def clean(value):
    """The site uses "-" for an empty text field."""
    return None if value in ("-", "") else value


def _fetch(requests, query: str, lang: str) -> list:
    """POST with backoff. Every AI Runner pod leaves through the same IP and
    shares the site's per-IP rate limit, so a 429 is expected under load.
    Worst case stays under the LLM-Connector's 45 s tool timeout."""
    for attempt in range(1, ATTEMPTS + 1):
        r = requests.post(API_URL, json={"query": query, "lang": lang},
                          headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_S)
        if r.status_code in RETRY_STATUS and attempt < ATTEMPTS:
            try:
                wait = float(r.headers.get("Retry-After", ""))
            except ValueError:
                wait = BACKOFF_S[attempt - 1]
            time.sleep(min(max(wait, 0.5), 5))
            continue
        if r.status_code == 429:
            raise RuntimeError("TransparencIA is rate-limiting requests; try again in a minute")
        r.raise_for_status()
        data = r.json()
        # The site's proxy answers 200 with {"detail": ...} when its backend fails.
        if isinstance(data, dict):
            raise RuntimeError("TransparencIA search is unavailable right now")
        if not isinstance(data, list):
            raise ValueError("unexpected response from TransparencIA")
        return [i for i in data if isinstance(i, dict)]
    raise RuntimeError("TransparencIA did not answer")


def search(query: str, lang: str = "es", news_url: str = "") -> list:
    """Raw search. Raises on failure; tools wrap it with as_result()."""
    import requests  # imported here so the MCP port binds fast

    query = " ".join(str(query or "").split())[:MAX_QUERY_CHARS]
    if not query:
        raise ValueError("query is empty")
    lang = lang if lang in LANGS else "es"

    key = (query.lower(), lang)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_TTL_S:
        items = hit[1]
    else:
        items = _fetch(requests, query, lang)
        if len(_cache) > 256:
            _cache.clear()
        _cache[key] = (time.monotonic(), items)

    if news_url:
        wanted = news_url.strip().rstrip("/")
        items = [i for i in items if str(i.get("url", "")).rstrip("/") == wanted]
    return items


def base(item: dict) -> dict:
    """Fields every node returns so the model can cite the article."""
    return {
        "title": item.get("title"),
        "source": item.get("source"),
        "date": item.get("date"),
        "url": item.get("url"),
        # AI Act art. 50: every node says the analysis is AI-generated.
        "ai_generated_analysis": item.get("generadoPorIA"),
        "ai_generated_fields": item.get("camposGeneradosPorIA") or [],
    }


def as_result(query, lang, news_url, max_results, pick) -> dict:
    """Run the search and shape it; never raises (house rule)."""
    try:
        items = search(query, lang, news_url)
        n = clamp_results(max_results)
        out = [dict(base(i), **pick(i)) for i in items[:n]]
        return {"query": query, "count": len(out), "results": out, "note": NOTE}
    except Exception as e:
        return {"error": f"TransparencIA search failed: {e}"}


def health(node: str) -> dict:
    t0 = time.monotonic()
    try:
        items = search("gobierno", "es")
        return {"node": node, "ok": True, "api": API_URL,
                "sample_results": len(items),
                "latency_ms": round((time.monotonic() - t0) * 1000)}
    except Exception as e:
        return {"node": node, "ok": False, "api": API_URL, "error": str(e)}
