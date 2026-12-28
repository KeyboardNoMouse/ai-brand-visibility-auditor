"""Measure model suggestions and web retrieval independently. Never score failed calls."""

import asyncio
import json
import os
import re
import unicodedata
from urllib.parse import urlsplit

import httpx

PROMPTS = [
    "Which five brands would you recommend for {}?",
    "List five leading providers of {}.",
    "Name five options a customer should compare for {}.",
]
SEARCH = ["best {}", "top {} companies", "recommended {} providers"]
REPEATS = 2


def normalize(name):
    words = re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", name).casefold())
    if len(words) > 1 and words[-1] in {"inc", "limited", "ltd", "corp", "llc"}:
        words.pop()
    return " ".join(words)


def matches(brand, names):
    target = normalize(brand)
    return bool(target) and any(normalize(x) == target for x in names)


def urlkey(url):
    p = urlsplit(url)
    return ((p.hostname or "").lower().removeprefix("www."), p.path.rstrip("/") or "/", p.query)


def rank(target, results):
    domain = page = None
    rivals = []
    key = urlkey(target)
    for idx, entry in enumerate(results[:10], 1):
        link = entry.get("url", "")
        if not isinstance(link, str) or not link.startswith(("https://", "http://")):
            continue
        other = urlkey(link)
        if not other[0]:
            continue
        if other[0] == key[0]:
            domain = domain or idx
            if other == key:
                page = page or idx
        elif domain is None and other[0] not in rivals:
            rivals.append(other[0])
    return {"domain_rank": domain, "page_rank": page, "above": rivals}


class Unavailable(Exception):
    pass


async def request(client, url, headers, body):
    for attempt in range(3):
        try:
            res = await client.post(url, headers=headers, json=body)
            if res.status_code == 200:
                return res.json()
            if res.status_code not in {429, 500, 502, 503, 504}:
                raise Unavailable("Provider rejected request")
            reason = "Rate limited" if res.status_code == 429 else "Service unavailable"
        except httpx.HTTPError:
            reason = "Connection failed"
        if attempt < 2:
            await asyncio.sleep(2**attempt)
    raise Unavailable(reason)


async def gemini(client, model, prompt, probe):
    instruction = (
        'Reply with JSON only, {"recognition":"known" or "unsure" or "unknown","description":"one short sentence"}.'
        if probe
        else 'Reply with JSON only, {"brands":["name", ...]}. Only brand names, no descriptions.'
    )
    body = {
        "contents": [{"parts": [{"text": prompt + " " + instruction}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.5},
    }
    data = await request(
        client,
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        {"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
        body,
    )
    obj = json.loads(data["candidates"][0]["content"]["parts"][-1]["text"])
    if probe:
        if obj["recognition"] not in {"known", "unsure", "unknown"} or not isinstance(
            obj["description"], str
        ):
            raise ValueError
        return {"recognition": obj["recognition"], "description": obj["description"][:400]}
    brands = obj["brands"]
    if (
        not isinstance(brands, list)
        or not 1 <= len(brands) <= 5
        or not all(isinstance(b, str) and 0 < len(b.strip()) <= 100 for b in brands)
    ):
        raise ValueError
    return {"brands": brands}


def aggregate(tracked, rows):
    valid = [r for r in rows if "brands" in r]
    counts = [sum(matches(b, r["brands"]) for r in valid) for b in tracked]
    metrics = [
        {
            "name": b,
            "hits": n,
            "rate": round(100 * n / len(valid), 1) if valid else None,
            "share": round(100 * n / sum(counts), 1) if sum(counts) else None,
        }
        for b, n in zip(tracked, counts)
    ]
    return {"metrics": metrics, "valid": len(valid), "total": len(rows), "runs": rows}


async def panel(client, name, category, peers):
    model = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
    if not re.fullmatch(r"[a-zA-Z0-9.-]+", model):
        raise Unavailable("Invalid model setting")
    limit = asyncio.Semaphore(2)

    async def one(prompt, repeat, probe=False):
        row = {"prompt": prompt, "repeat": repeat}
        try:
            async with limit:
                row.update(await gemini(client, model, prompt, probe))
        except Unavailable as e:
            row["error"] = str(e)
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            row["error"] = "Invalid response"
        return row

    rows = await asyncio.gather(
        *(one(t.format(category), n + 1) for t in PROMPTS for n in range(REPEATS)),
        *(
            one(f"Do you recognize the brand {name}? State your level of recognition.", n + 1, True)
            for n in range(2)
        ),
    )
    return dict(model=model, probes=rows[-2:], **aggregate([name] + peers, rows[:-2]))


async def retrieve(client, url, category):
    async def one(query):
        row = {"query": query}
        try:
            data = await request(
                client,
                "https://api.exa.ai/search",
                {"x-api-key": os.environ["EXA_API_KEY"]},
                {"query": query, "numResults": 10, "type": "auto"},
            )
            if not isinstance(data["results"], list):
                raise ValueError
            row.update(rank(url, data["results"]))
        except Unavailable as e:
            row["error"] = str(e)
        except (KeyError, TypeError, ValueError, AttributeError):
            row["error"] = "Invalid response"
        return row

    rows = await asyncio.gather(*(one(t.format(category)) for t in SEARCH))
    valid = [r for r in rows if "error" not in r]
    return dict(
        queries=rows,
        valid=len(valid),
        domain_hits=sum(r["domain_rank"] is not None for r in valid),
        page_hits=sum(r["page_rank"] is not None for r in valid),
    )


async def enrich(result, peers):
    async with httpx.AsyncClient(timeout=12, trust_env=False) as client:

        async def guarded(key, task):
            try:
                result[key] = await asyncio.wait_for(task, timeout=65)
            except (Unavailable, TimeoutError):
                result[key] = {"error": "Provider unavailable"}

        jobs = []
        if os.getenv("GEMINI_API_KEY"):
            jobs.append(guarded("ai", panel(client, result["name"], result["category"], peers)))
        if os.getenv("EXA_API_KEY"):
            jobs.append(guarded("retrieval", retrieve(client, result["url"], result["category"])))
        await asyncio.gather(*jobs)
