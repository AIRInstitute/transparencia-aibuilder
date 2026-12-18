# SPDX-License-Identifier: MIT
"""Error handling without network: 429 backoff, 200 + {"detail"}, nulls.

    python tests/test_offline.py
"""
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import transparencia_api as api  # noqa: E402

api.time.sleep = lambda s: None  # no real waiting


class Resp:
    def __init__(self, code, body, headers=None):
        self.status_code, self._body, self.headers = code, body, headers or {}

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def fake(*responses):
    seq = list(responses)
    mod = types.SimpleNamespace(calls=0)

    def post(*a, **k):
        mod.calls += 1
        return seq.pop(0)
    mod.post = post
    sys.modules["requests"] = mod
    api._cache.clear()
    return mod


ITEM = {"title": "t", "source": "s", "date": "2025-01-01", "url": "u",
        "generadoPorIA": True, "sensacionalismo": None, "clickbait": None}
pick = lambda i: {"clickbait": i.get("clickbait"), "sensationalism": i.get("sensacionalismo")}
fails = 0


def check(name, cond):
    global fails
    fails += not cond
    print("OK  " if cond else "FAIL", name)


m = fake(Resp(429, None), Resp(429, None, {"Retry-After": "2"}), Resp(200, [ITEM]))
r = api.as_result("q", "es", "", 5, pick)
check("429 twice then 200 -> results", r.get("count") == 1 and m.calls == 3)

m = fake(Resp(429, None), Resp(429, None), Resp(429, None))
r = api.as_result("q", "es", "", 5, pick)
check("429 three times -> error dict", "rate-limiting" in r.get("error", "") and m.calls == 3)

fake(Resp(200, {"detail": "Internal error"}))
r = api.as_result("q", "es", "", 5, pick)
check("200 with detail -> error dict", "unavailable" in r.get("error", ""))

fake(Resp(200, [ITEM]))
r = api.as_result("q", "es", "", 5, pick)
res = r["results"][0]
check("nulls pass through", res["clickbait"] is None and res["sensationalism"] is None)
check("AI flag on every result", res["ai_generated_analysis"] is True)

fake(Resp(200, "not a list"))
check("odd body -> error dict", "error" in api.as_result("q", "es", "", 5, pick))
same = api.same_article
check("url: www, https, slash and utm ignored",
      same("https://www.Example.com/a/b/?utm_source=x&utm_medium=y#top") == same("http://example.com/a/b"))
check("url: real query parameters still count",
      same("https://example.com/n?id=1") != same("https://example.com/n?id=2"))
m = fake(Resp(200, [dict(ITEM, url="https://www.example.com/a"), dict(ITEM, url="https://example.com/b")]))
r = api.as_result("q", "es", "http://example.com/a/?utm_campaign=z", 5, pick)
check("news_url filter finds the article despite www and utm", r.get("count") == 1)

sys.exit(fails)
