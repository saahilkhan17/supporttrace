"""Diagnostic tools. The agent may only use these controlled tools:
log search, API diagnostics, read-only SQL, documentation search.
No shell, no arbitrary SQL writes, no destructive operations."""
import os, re, time
import httpx
from sqlalchemy import text
from .db import SessionLocal
from .scenarios import DOCS
from .models import KnowledgeArticle

SIM_BASE_URL = os.getenv("SIM_BASE_URL", "").rstrip("/")

_transports = {}
async def _client():
    if SIM_BASE_URL:
        return httpx.AsyncClient(base_url=SIM_BASE_URL, timeout=8)
    from .sim_main import app as sim_app
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=sim_app), base_url="http://sim", timeout=8)

async def sim_request(method, path, headers=None, json=None):
    start = time.time()
    async with await _client() as c:
        r = await c.request(method, path, headers=headers or {}, json=json)
    try: body = r.json()
    except Exception: body = {"raw": r.text[:500]}
    return {"status": r.status_code, "body": body, "ms": round((time.time() - start) * 1000), "path": path}

async def log_search(q="", level="", error_code="", request_id=""):
    params = {k: v for k, v in {"q": q, "level": level, "error_code": error_code, "request_id": request_id}.items() if v}
    qs = "&".join(f"{k}={v}" for k, v in params.items())
    async with await _client() as c:
        r = await c.get(f"/sim/logs?{qs}")
    return r.json().get("logs", [])

async def api_diagnostic(method, path, headers=None, json=None):
    return await sim_request(method, path, headers, json)

ALLOWED_TABLES = {"app_users", "app_orders"}
FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|truncate|grant|revoke|create|replace)\b", re.I)

def sql_investigation(query: str):
    """Execute an approved read-only query. Rejects anything else."""
    q = query.strip().rstrip(";")
    if ";" in q: raise ValueError("Multiple statements are not allowed")
    if not q.lower().startswith("select"): raise ValueError("Only SELECT queries are allowed")
    if FORBIDDEN.search(q): raise ValueError("Write statements are not allowed")
    tables = set(re.findall(r"\bfrom\s+(\w+)|join\s+(\w+)", q, re.I))
    used = {a or b for a, b in tables}
    if not used.issubset(ALLOWED_TABLES): raise ValueError(f"Query touches non-allowlisted tables: {used - ALLOWED_TABLES}")
    db = SessionLocal()
    try:
        rows = db.execute(text(q)).mappings().all()
        return [dict(r) for r in rows[:50]]
    finally:
        db.close()

def doc_search(query: str, db=None):
    terms = set(re.findall(r"[a-z0-9]+", query.lower()))
    hits = []
    for d in DOCS:
        score = len(terms & set(re.findall(r"[a-z0-9]+", (d["title"] + " " + d["body"] + " " + " ".join(d["tags"])).lower())))
        if score: hits.append({"title": d["title"], "excerpt": d["body"], "source": "troubleshooting-guide", "score": score})
    if db is not None:
        for a in db.query(KnowledgeArticle).all():
            score = len(terms & set(re.findall(r"[a-z0-9]+", (a.title + a.root_cause + a.verified_resolution).lower())))
            if score: hits.append({"title": a.title, "excerpt": a.verified_resolution, "source": "verified-knowledge", "score": score, "article_id": a.id})
    return sorted(hits, key=lambda h: -h["score"])[:5]
