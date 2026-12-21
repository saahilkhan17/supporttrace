"""Diagnostic tools. The agent may only use these controlled tools:
log search, API diagnostics, read-only SQL, documentation search.
No shell, no arbitrary SQL writes, no destructive operations."""
import os
import re
import time

import httpx
from sqlalchemy import text

from .db import SessionLocal
from .models import KnowledgeArticle
from .scenarios import DOCS

SIM_BASE_URL = os.getenv("SIM_BASE_URL", "").rstrip("/")

async def _client():
    if SIM_BASE_URL:
        return httpx.AsyncClient(base_url=SIM_BASE_URL, timeout=8)
    from .sim_main import app as sim_app
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=sim_app), base_url="http://sim", timeout=8)

async def sim_request(method, path, headers=None, json=None):
    start = time.time()
    async with await _client() as c:
        r = await c.request(method, path, headers=headers or {}, json=json)
    try:
        body = r.json()
    except Exception:
        body = {"raw": r.text[:500]}
    return {"status": r.status_code, "body": body, "ms": round((time.time() - start) * 1000), "path": path}


async def log_search(q="", level="", error_code="", request_id=""):
    raw_params = {"q": q, "level": level, "error_code": error_code, "request_id": request_id}
    params = {k: v for k, v in raw_params.items() if v}
    qs = "&".join(f"{k}={v}" for k, v in params.items())
    async with await _client() as c:
        r = await c.get(f"/sim/logs?{qs}")
    return r.json().get("logs", [])

async def api_diagnostic(method, path, headers=None, json=None):
    return await sim_request(method, path, headers, json)

ALLOWED_TABLES = {"app_users", "app_orders"}
FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|grant|revoke|create|replace|pragma|attach|detach)\b",
    re.I,
)
_IDENT_PART = r'(?:"[^"]*"|`[^`]*`|\[[^\]]*\]|\'[^\']*\'|[A-Za-z_]\w*)'
_TABLE_REF = re.compile(rf"({_IDENT_PART}(?:\s*\.\s*{_IDENT_PART})*)")
_FROM_JOIN = re.compile(r'\b(?:from|join)(?:\s+|(?=["`\[(\']))', re.I)
_CLAUSE_END = re.compile(
    r"\b(?:where|group|having|order|limit|offset|union|except|intersect|join|inner|left|right|full|cross|natural|on|using)\b|\)",
    re.I,
)


def _normalize_ident(raw: str) -> str:
    parts = [p.strip() for p in re.split(r"\s*\.\s*", raw.strip())]
    cleaned = []
    for p in parts:
        if len(p) >= 2 and (
            (p[0] == '"' and p[-1] == '"')
            or (p[0] == "`" and p[-1] == "`")
            or (p[0] == "[" and p[-1] == "]")
            or (p[0] == "'" and p[-1] == "'")
        ):
            p = p[1:-1]
        cleaned.append(p.lower())
    return ".".join(cleaned)


def _extract_tables(q: str) -> set[str]:
    used: set[str] = set()
    for m in _FROM_JOIN.finditer(q):
        rest = q[m.end():]
        if rest.startswith("("):
            # Subquery: its own FROM/JOIN clauses will be visited in subsequent matches.
            continue
        keyword = m.group(0).strip().lower()
        if keyword.startswith("from"):
            end_m = _CLAUSE_END.search(rest)
            segment = rest[: end_m.start()] if end_m else rest
            for item in segment.split(","):
                item = item.strip()
                if not item or item.startswith("("):
                    continue
                tm = _TABLE_REF.match(item)
                if tm:
                    used.add(_normalize_ident(tm.group(1)))
        else:
            tm = _TABLE_REF.match(rest)
            if tm:
                used.add(_normalize_ident(tm.group(1)))
    return used


def sql_investigation(query: str):
    """Execute an approved read-only query. Rejects anything else."""
    q = query.strip().rstrip(";")
    if ";" in q:
        raise ValueError("Multiple statements are not allowed")
    if "--" in q or "/*" in q or "*/" in q:
        raise ValueError("SQL comments are not allowed")
    if not re.match(r"^select\b", q, re.I):
        raise ValueError("Only SELECT queries are allowed")
    if FORBIDDEN.search(q):
        raise ValueError("Write statements are not allowed")
    used = _extract_tables(q)
    if not used.issubset(ALLOWED_TABLES):
        raise ValueError(f"Query touches non-allowlisted tables: {sorted(used - ALLOWED_TABLES)}")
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
        doc_text = (d["title"] + " " + d["body"] + " " + " ".join(d["tags"])).lower()
        score = len(terms & set(re.findall(r"[a-z0-9]+", doc_text)))
        if score:
            hits.append({"title": d["title"], "excerpt": d["body"], "source": "troubleshooting-guide", "score": score})
    if db is not None:
        for a in db.query(KnowledgeArticle).all():
            score = len(terms & set(re.findall(r"[a-z0-9]+", (a.title + a.root_cause + a.verified_resolution).lower())))
            if score:
                hits.append({
                    "title": a.title,
                    "excerpt": a.verified_resolution,
                    "source": "verified-knowledge",
                    "score": score,
                    "article_id": a.id,
                })
    return sorted(hits, key=lambda h: -h["score"])[:5]
