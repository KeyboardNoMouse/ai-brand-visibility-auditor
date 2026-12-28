"""Single-workspace FastAPI service with public examples and private audit history."""

import asyncio
import json
import os
import secrets
import sqlite3
import time
from collections import deque
from contextlib import asynccontextmanager, closing
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .fetch import FetchError, collect, public_url
from .measure import snapshot
from .panel import enrich, normalize

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
DB = Path(os.getenv("SIGNAL_DB", ROOT / "private" / "audits.db"))
SAMPLES = json.loads((ROOT / "data" / "snapshots.json").read_text())
TOKEN = os.getenv("AUDIT_TOKEN", "").strip()
limiter = deque()
active = set()


def sql(statement, params=()):
    with closing(sqlite3.connect(DB)) as conn, conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(statement, params)]


@asynccontextmanager
async def lifespan(app):
    if TOKEN:
        if len(TOKEN) < 24 or not TOKEN.isascii():
            raise RuntimeError("AUDIT_TOKEN must be at least 24 ASCII characters")
        DB.parent.mkdir(exist_ok=True, parents=True)
        sql(
            "CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, name TEXT, url TEXT, created TEXT, status TEXT, result TEXT, error TEXT)"
        )
        sql(
            "UPDATE jobs SET status='failed', error='Interrupted by restart. Run again.' WHERE status IN ('queued','reading','evaluating')"
        )
    yield


app = FastAPI(
    title="Signal • Brand Visibility",
    version="2.0.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


@app.middleware("http")
async def headers(request: Request, call_next):
    res = await call_next(request)
    if request.url.path.startswith("/api/"):
        res.headers["Cache-Control"] = "no-store"
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["X-Frame-Options"] = "DENY"
    res.headers["Referrer-Policy"] = "no-referrer"
    res.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    return res


class Audit(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=60)
    url: str = Field(max_length=2048)
    category: str = Field(min_length=3, max_length=90)
    peers: list[str] = Field(default_factory=list, max_length=4)

    @field_validator("url")
    @classmethod
    def check_url(cls, value):
        return str(public_url(value))

    @model_validator(mode="after")
    def separate_names(self):
        names = [self.name, *self.peers]
        keys = [normalize(n) for n in names]
        if any(
            not normalize(n) or not all(c.isalnum() or c in " .&+,'’()-/" for c in n)
            for n in names + [self.category]
        ):
            raise ValueError("Enter plain brand names and a short market category.")
        if any(len(n) > 60 for n in names) or len(set(keys)) != len(keys):
            raise ValueError("Enter distinct brand names of up to 60 characters.")
        if any(f" {k} " in f" {normalize(self.category)} " for k in keys):
            raise ValueError("Leave the tracked brands out of the category.")
        return self


def auth(authorization: str = Header(default="")):
    if not TOKEN or not secrets.compare_digest(
        authorization.encode(), ("Bearer " + TOKEN).encode()
    ):
        raise HTTPException(401, "Enter a valid workspace token.")


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "enabled": bool(TOKEN),
        "gemini": bool(TOKEN and os.getenv("GEMINI_API_KEY")),
        "exa": bool(TOKEN and os.getenv("EXA_API_KEY")),
    }


@app.get("/api/examples")
def examples():
    return SAMPLES


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


async def run(job, req):
    try:
        sql("UPDATE jobs SET status='reading' WHERE id=?", (job,))
        async with asyncio.timeout(120):
            page, files = await collect(req.url)
            result = await asyncio.to_thread(snapshot, req.name, req.category, page, files, now())
            result.update(id=job, source="live")
            sql("UPDATE jobs SET status='evaluating' WHERE id=?", (job,))
            await enrich(result, req.peers)
            sql("UPDATE jobs SET status='done',result=? WHERE id=?", (json.dumps(result), job))
    except Exception as exc:
        error = (
            str(exc)
            if isinstance(exc, FetchError)
            else "Unable to audit this page. Check the public URL, static content and site availability."
        )
        sql("UPDATE jobs SET status='failed',error=? WHERE id=?", (error, job))
    finally:
        active.discard(job)


@app.post("/api/audits", status_code=202, dependencies=[Depends(auth)])
async def create(req: Audit, tasks: BackgroundTasks):
    timestamp = time.monotonic()
    while limiter and timestamp - limiter[0] >= 3600:
        limiter.popleft()
    if len(active) >= 2 or len(limiter) >= 20:
        raise HTTPException(429, "Limit reached. Allow two active jobs and 20 starts per hour.")
    job = uuid4().hex
    sql("INSERT INTO jobs VALUES(?,?,?,?,'queued',NULL,NULL)", (job, req.name, req.url, now()))
    active.add(job)
    limiter.append(timestamp)
    tasks.add_task(run, job, req)
    return {"id": job, "status": "queued"}


@app.get("/api/audits", dependencies=[Depends(auth)])
def history():
    return sql(
        "SELECT id,name,url,created,status,error,json_extract(result,'$.score') AS score FROM jobs ORDER BY rowid DESC LIMIT 100"
    )


@app.get("/api/audits/{job}", dependencies=[Depends(auth)])
def detail(job: str):
    rows = sql("SELECT * FROM jobs WHERE id=?", (job,))
    if not rows:
        raise HTTPException(404, "Unknown audit.")
    row = rows[0]
    row["result"] = json.loads(row["result"]) if row["result"] else None
    return row


web = ROOT / "frontend" / "out"
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True))
