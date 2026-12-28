"""Network-free tests at the page, provider, storage and HTTP boundaries."""

import asyncio
import json
from collections import deque

import aiohttp
import httpx
import pytest
from app import fetch, main, panel
from app.measure import crawler_rules, snapshot
from fastapi.testclient import TestClient

URL = "https://acme.example/public/product"
HTML = (
    '<title>Acme</title><h1>Product</h1><h2>Features</h2><img src="x"><img alt=""><p>'
    + "sample " * 320
    + "</p>"
)
RULES = "User-agent: *\nDisallow: /\nAllow: /public/\nAllow: /llms.txt"
FILES = {
    "/robots.txt": ("", 200, "text/plain", RULES),
    "/llms.txt": ("", 200, "text/plain", "# Acme\n[Link](https://acme.example/public/)"),
}
PAGE = (URL, 200, "text/html", HTML)
BODY = {"name": "Acme", "url": URL, "category": "payment processing", "peers": ["Brando"]}
TOKEN = "offline-test-workspace-token"
AUTH = {"Authorization": "Bearer " + TOKEN}


@pytest.fixture(autouse=True)
def workspace(monkeypatch, tmp_path):
    for key in ["EXA_API_KEY", "GEMINI_API_KEY", "GEMINI_MODEL"]:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(main, "DB", tmp_path / "test.db")
    monkeypatch.setattr(main, "TOKEN", TOKEN)
    monkeypatch.setattr(main, "limiter", deque())

    async def fake(url):
        return PAGE, FILES

    monkeypatch.setattr(main, "collect", fake)


def test_no_token_readonly(monkeypatch):
    monkeypatch.setattr(main, "TOKEN", "")
    with TestClient(main.app) as c:
        assert c.get("/api/health").json()["enabled"] is False
        assert c.post("/api/audits", json=BODY, headers=AUTH).status_code == 401
        assert not main.DB.exists()


def test_examples_have_evidence():
    with TestClient(main.app) as c:
        reports = c.get("/api/examples").json()
        assert len(reports) == 10
        for r in reports:
            assert len(r["bots"]) == 8 and len(r["checks"]) == 8
            assert sum(t["points"] for t in r["checks"]) == 100
            assert round(sum(t["earned"] for t in r["checks"]), 1) == r["score"]
            assert r["ai"] is None and r["retrieval"] is None


def test_private_history_and_restart():
    with TestClient(main.app) as c:
        assert c.get("/api/audits").status_code == 401
        job = c.post("/api/audits", json=BODY, headers=AUTH)
        assert job.status_code == 202
        path = "/api/audits/" + job.json()["id"]
        assert c.get(path).status_code == 401
        result = c.get(path, headers=AUTH).json()["result"]
        assert result["ai"] is None and result["retrieval"] is None
        assert result["missing"] == 1 and result["words"] >= 320
        assert any("alt attributes" in (check["fix"] or "") for check in result["checks"])
        main.sql("UPDATE jobs SET status='reading',result=NULL")
    with TestClient(main.app) as c:
        assert c.get("/api/audits", headers=AUTH).json()[0]["status"] == "failed"


def test_throttle():
    with TestClient(main.app) as c:
        main.limiter.extend([main.time.monotonic()] * 20)
        assert c.post("/api/audits", json=BODY, headers=AUTH).status_code == 429


@pytest.mark.parametrize(
    "changes",
    [
        {"name": " "},
        {"peers": ["ACME Inc."]},
        {"category": "Acme payments"},
        {"url": "http://example.com"},
        {"url": "https://localhost/"},
        {"url": "https://example.com:9000"},
        {"url": "https://example.com/?token=a"},
        {"url": "https://example.com@acme.example"},
    ],
)
def test_input(changes):
    with TestClient(main.app) as c:
        assert c.post("/api/audits", json=BODY | changes, headers=AUTH).status_code == 422


def test_resolver(monkeypatch):
    async def mixed(*args):
        return [{"host": "8.8.8.8"}, {"host": "127.0.0.1"}]

    monkeypatch.setattr(aiohttp.ThreadedResolver, "resolve", mixed)

    async def check():
        with pytest.raises(fetch.FetchError):
            await fetch.PublicResolver().resolve("acme.example")

    asyncio.run(check())


def test_longest_rule():
    state, bots = crawler_rules(URL, FILES["/robots.txt"])
    assert state == "Found" and all(b["allowed"] for b in bots)


def test_redirect_respects_policy_and_uses_llms_only():
    visits = []

    async def read(url, limit):
        visits.append(url.path)
        if url.path in FILES:
            return FILES[url.path]
        assert url.path == "/public/product"
        return str(url), 302, "", "/private"

    page, files = asyncio.run(fetch.read_site(URL, read))
    result = snapshot("Acme", "payments", page, files, "test")
    assert visits == ["/robots.txt", "/public/product", "/llms.txt"]
    assert result["score"] is None and result["llms_links"] == 1
    assert not any(b["allowed"] for b in result["bots"])


def test_unknown_policy_conservative():
    async def read(url, limit):
        assert url.path == "/robots.txt"
        return "", 503, "", ""

    with pytest.raises(fetch.FetchError):
        asyncio.run(fetch.read_site(URL, read))


def test_no_llms_if_disallowed():
    async def read(url, limit):
        assert url.path == "/robots.txt"
        return "", 200, "text/plain", "User-agent: *\nDisallow: /"

    page, files = asyncio.run(fetch.read_site(URL, read))
    assert page[1] == 0 and files["/llms.txt"][1] == 0


@pytest.mark.parametrize("code", [403, 429, 503])
def test_blocked_page(code):
    result = snapshot("Acme", "payments", (URL, code, "", ""), FILES, "test")
    assert result["score"] is None and result["llms"] == "Found"


def test_retrieval_distinguishes_page():
    hits = panel.rank(
        URL,
        [
            {"url": "https://other.example"},
            {"url": "https://www.acme.example/about"},
            {"url": URL + "/"},
        ],
    )
    assert hits == {"domain_rank": 2, "page_rank": 3, "above": ["other.example"]}
    assert panel.rank(URL, [{"url": "https://acme.example/about"}])["page_rank"] is None


def test_partial_failure():
    rows = [{"brands": ["ACME, Inc.", "Acme", "Brando"]}] * 3 + [{"error": "Rate limited"}] * 3
    result = panel.aggregate(["Acme", "Brando"], rows)
    assert result["valid"] == 3 and result["total"] == 6
    assert result["metrics"][0] == {"name": "Acme", "hits": 3, "rate": 100, "share": 50}


def test_all_failed_private(monkeypatch):
    secret = "private-dummy-key"
    monkeypatch.setenv("GEMINI_API_KEY", secret)

    async def fast(_):
        pass

    monkeypatch.setattr(panel.asyncio, "sleep", fast)

    def responder(req):
        assert secret not in str(req.url) and req.headers["x-goog-api-key"] == secret
        return httpx.Response(429, text="error " + secret)

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as c:
            return await panel.panel(c, "Acme", "payments", [])

    data = asyncio.run(check())
    assert secret not in json.dumps(data)
    assert data["metrics"][0]["rate"] is None and data["valid"] == 0


def test_shared_panel_and_probes(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    descriptions = iter(
        ["Acme is a payment processing company", "Acme provides online payment infrastructure"]
    )

    def reply(req):
        prompt = json.loads(req.content)["contents"][0]["parts"][0]["text"]
        if "recognize" in prompt:
            obj = {"recognition": "known", "description": next(descriptions)}
        else:
            assert "Acme" not in prompt and "Brando" not in prompt
            obj = {"brands": ["Brando", "Acme"]}
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(obj)}]}}]}
        )

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as c:
            return await panel.panel(c, "Acme", "payments", ["Brando"])

    result = asyncio.run(check())
    assert result["valid"] == 6 and result["metrics"][1]["share"] == 50
    assert len(result["probes"]) == 2 and "hallucinated" not in json.dumps(result)


def test_exa_coverage(monkeypatch):
    monkeypatch.setenv("EXA_API_KEY", "test")

    def reply(req):
        query = json.loads(req.content)["query"]
        if query.startswith("best"):
            return httpx.Response(401)
        return httpx.Response(200, json={"results": [{"url": URL}]})

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as c:
            return await panel.retrieve(c, URL, "payments")

    result = asyncio.run(check())
    assert result["valid"] == result["page_hits"] == 2


def test_new_host_requires_new_policy():
    visits = []

    async def read(url, limit):
        visits.append(str(url))
        if url.host == "other.example":
            assert url.path == "/robots.txt"
            return str(url), 200, "text/plain", "User-agent: SignalAudit\nDisallow: /"
        if url.path == "/robots.txt":
            return str(url), 404, "", ""
        return str(url), 301, "", "https://other.example/home"

    page, _ = asyncio.run(fetch.read_site(URL, read))
    assert page[1] == 0
    assert visits == ["https://acme.example/robots.txt", URL, "https://other.example/robots.txt"]


def test_challenge_and_html_soft_404():
    page = (URL, 200, "text/html", "<title>Just a moment</title>" + "Loading " * 50)
    files = FILES | {"/llms.txt": ("", 200, "text/html", "<body>Home</body>")}
    result = snapshot("Acme", "payments", page, files, "test")
    assert result["score"] is None and result["llms"] == "Unavailable"


def test_full_job_with_mock_provider_errors(monkeypatch):
    key = "never-return-this-dummy"
    monkeypatch.setenv("GEMINI_API_KEY", key)
    monkeypatch.setenv("EXA_API_KEY", key)

    def responder(req):
        return httpx.Response(401, text=key)

    real = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(responder), **kw)
    )
    with TestClient(main.app) as client:
        started = client.post("/api/audits", json=BODY, headers=AUTH)
        job = client.get("/api/audits/" + started.json()["id"], headers=AUTH)
        assert key not in job.text
        report = job.json()["result"]
        assert report["score"] is not None and report["ai"]["metrics"][0]["rate"] is None
        assert report["ai"]["valid"] == report["retrieval"]["valid"] == 0
