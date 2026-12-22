import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from . import agent, llm, security_plane, tools
from .db import Base, SessionLocal, engine, get_db
from .models import AppOrder, AppUser, Case, EvalRun, Evidence, Investigation, KnowledgeArticle
from .scenarios import BY_ID, SCENARIOS

STATIC = Path(__file__).parent / "static"


def seed(db: Session):
    if db.query(AppUser).count() == 0:
        db.add_all([AppUser(id=1, email="ADMIN@EXAMPLE.COM", name="Admin", role="admin"),
                    AppUser(id=2, email="customer@example.com", name="Customer", role="customer")])
    if db.query(AppOrder).count() == 0:
        db.add_all([AppOrder(id=1001, user_email="customer@example.com", status="paid", total_cents=2599),
                    AppOrder(id=2002, user_email="customer@example.com", status="paid", total_cents=4999)])
    db.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()
    yield


app = FastAPI(title="SupportTrace", lifespan=lifespan)

class CaseIn(BaseModel):
    title: str
    description: str
    severity: str = "Medium"
    category: str = "General"
    scenario_id: str | None = None

class ReviewIn(BaseModel):
    action: str  # approve_diagnosis, reject, request_more, escalate, approve_resolution
    comment: str = ""

@app.get("/api/health")
def health(): return {"status": "ok", "service": "supporttrace"}

@app.get("/api/ai/status")
def ai_status():
    return {
        "llm": llm.status(),
        "mode": "llm" if llm.enabled() else "deterministic",
        "security_plane": security_plane.capabilities(),
    }

@app.get("/api/scenarios")
def scenarios(): return SCENARIOS

@app.get("/api/cases")
def list_cases(q: str = "", status: str = "", db: Session = Depends(get_db)):
    rows = db.query(Case).order_by(Case.created_at.desc()).all()
    if q:
        rows = [r for r in rows if q.lower() in (r.title + r.description).lower()]
    if status:
        rows = [r for r in rows if r.status == status]
    return [vars_c(r) for r in rows]

def vars_c(r):
    d = {k: getattr(r, k) for k in ["id", "title", "description", "severity", "category", "status", "scenario_id"]}
    d["created_at"] = r.created_at.isoformat() if r.created_at else None
    return d

@app.post("/api/cases", status_code=201)
async def create_case(payload: CaseIn, db: Session = Depends(get_db)):
    c = Case(title=payload.title, description=payload.description, severity=payload.severity,
             category=payload.category or "General", scenario_id=payload.scenario_id)
    db.add(c)
    db.commit()
    db.refresh(c)
    if payload.scenario_id:
        await tools.sim_request("POST", f"/sim/scenarios/{payload.scenario_id}/activate")
    return vars_c(c)

@app.get("/api/cases/{cid}")
def get_case(cid: str, db: Session = Depends(get_db)):
    c = db.get(Case, cid)
    if not c:
        raise HTTPException(404, "case not found")
    invs = db.query(Investigation).filter_by(case_id=cid).order_by(Investigation.created_at.desc()).all()
    return {**vars_c(c), "investigations": [inv_out(i, db) for i in invs]}

def inv_out(i: Investigation, db: Session):
    ev = db.query(Evidence).filter_by(investigation_id=i.id).all()
    return {"id": i.id, "case_id": i.case_id, "status": i.status, "classification": i.classification,
            "hypotheses": i.hypotheses or [], "steps": i.steps or [], "diagnosis": i.diagnosis or {},
            "recommendation": i.recommendation or {}, "confidence": i.confidence, "reviews": i.reviews or [],
            "evidence": [{"id": e.id, "type": e.type, "source": e.source, "content": e.content, "stance": e.stance,
                          "hypothesis_id": e.hypothesis_id, "request_id": e.request_id,
                          "created_at": e.created_at.isoformat() if e.created_at else None} for e in ev],
            "created_at": i.created_at.isoformat() if i.created_at else None}

@app.post("/api/cases/{cid}/investigate", status_code=201)
async def investigate(cid: str, db: Session = Depends(get_db)):
    c = db.get(Case, cid)
    if not c:
        raise HTTPException(404, "case not found")
    c.status = "Investigating"
    db.commit()
    inv = Investigation(case_id=cid, status="running")
    db.add(inv)
    db.commit()
    db.refresh(inv)
    state = await agent.run_investigation(vars_c(c))
    inv.classification = state["classification"]
    inv.hypotheses = state["hypotheses"]
    inv.steps = state["steps"]
    inv.diagnosis = state["diagnosis"]
    inv.recommendation = state["recommendation"]
    inv.confidence = state["confidence"]
    inv.status = "awaiting_review"
    db.commit()
    agent.persist_evidence(inv.id, cid, state["evidence"])
    db.refresh(inv)
    c.status = "Awaiting Review"
    db.commit()
    return inv_out(inv, db)

@app.get("/api/investigations/{iid}")
def get_inv(iid: str, db: Session = Depends(get_db)):
    i = db.get(Investigation, iid)
    if not i:
        raise HTTPException(404, "investigation not found")
    return inv_out(i, db)

@app.post("/api/investigations/{iid}/review")
async def review(iid: str, payload: ReviewIn, db: Session = Depends(get_db)):
    i = db.get(Investigation, iid)
    if not i:
        raise HTTPException(404, "investigation not found")
    c = db.get(Case, i.case_id)
    i.reviews = (i.reviews or []) + [{"action": payload.action, "comment": payload.comment}]
    result = {"investigation": None, "verification": None}
    if payload.action == "approve_diagnosis":
        i.status = "approved"
    elif payload.action == "reject":
        i.status = "rejected"
        if c:
            c.status = "Open"
    elif payload.action == "request_more":
        i.status = "needs_more"
        if c:
            c.status = "Investigating"
    elif payload.action == "escalate":
        i.status = "escalated"
        if c:
            c.status = "Escalated"
    elif payload.action == "approve_resolution":
        if i.status != "approved":
            raise HTTPException(409, "Diagnosis must be approved before a resolution can be verified")
        action = (i.recommendation or {}).get("remediation_action")
        scenario_id = (i.diagnosis or {}).get("scenario_id")
        if not action or not scenario_id:
            raise HTTPException(422, "No verified remediation is available for this diagnosis")
        await tools.sim_request("POST", f"/sim/remediations/{action}")
        # repeatable verification probe
        sc = BY_ID[scenario_id]
        method, path, headers = sc["probe"]
        body = headers if method == "POST" else None
        hdrs = headers if method == "GET" else {}
        probe = await tools.api_diagnostic(method, path, hdrs, json=body)
        ok = (
            probe["status"] < 400
            and not (scenario_id == "slow_database_query" and probe["body"].get("took_ms", 0) > 1000)
            and not (scenario_id == "incorrect_sql_assumption" and probe["body"].get("count") == 0)
        )
        result["verification"] = {
            "probe": f"{method} {path}",
            "status": probe["status"],
            "body": probe["body"],
            "passed": ok,
        }
        if ok:
            i.status = "verified"
            if c:
                c.status = "Resolved"
            ev_ids = [e.id for e in db.query(Evidence).filter_by(investigation_id=i.id).all()]
            steps_text = "\n".join(s["node"] + ": " + s["detail"] for s in (i.steps or []))
            db.add(KnowledgeArticle(title=(i.diagnosis or {}).get("root_cause", "Verified resolution"),
                symptoms=c.description if c else "", root_cause=(i.diagnosis or {}).get("root_cause", ""),
                diagnostic_steps=steps_text, verified_resolution=(i.recommendation or {}).get("action", ""),
                evidence_ids=ev_ids, tags=[i.classification, (i.diagnosis or {}).get("error_code", "")],
                source_case_id=i.case_id, verification_status="verified"))
        else:
            i.status = "verification_failed"
    else:
        raise HTTPException(422, f"unknown review action {payload.action}")
    db.commit()
    db.refresh(i)
    result["investigation"] = inv_out(i, db)
    return result

@app.get("/api/knowledge")
def knowledge(q: str = "", db: Session = Depends(get_db)):
    rows = db.query(KnowledgeArticle).order_by(KnowledgeArticle.created_at.desc()).all()
    if q:
        rows = [r for r in rows if q.lower() in (r.title + r.root_cause + r.verified_resolution).lower()]
    return [{"id": r.id, "title": r.title, "symptoms": r.symptoms, "root_cause": r.root_cause,
             "diagnostic_steps": r.diagnostic_steps, "verified_resolution": r.verified_resolution,
             "evidence_ids": r.evidence_ids or [], "tags": r.tags or [], "source_case_id": r.source_case_id,
             "verification_status": r.verification_status} for r in rows]

@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db)):
    cases = db.query(Case).all()
    invs = db.query(Investigation).order_by(Investigation.created_at.desc()).all()
    return {"total_cases": len(cases),
            "open": sum(1 for c in cases if c.status == "Open"),
            "investigating": sum(1 for c in cases if c.status in ("Investigating", "Awaiting Review")),
            "resolved": sum(1 for c in cases if c.status == "Resolved"),
            "escalated": sum(1 for c in cases if c.status == "Escalated"),
            "recent_activity": [{"investigation_id": i.id, "case_id": i.case_id, "status": i.status,
                                 "root_cause": (i.diagnosis or {}).get("root_cause", ""),
                                 "confidence": i.confidence} for i in invs[:8]],
            "latest_steps": (invs[0].steps or []) if invs else []}

@app.post("/api/evaluations/run")
async def run_evaluations(db: Session = Depends(get_db)):
    await tools.sim_request("POST", "/sim/scenarios/reset")
    results = []
    for sc in SCENARIOS:
        start = time.time()
        await tools.sim_request("POST", f"/sim/scenarios/{sc['id']}/activate")
        c = Case(
            title=sc["title"],
            description=sc["symptom"],
            severity=sc["severity"],
            category=sc["category"],
            scenario_id=sc["id"],
        )
        db.add(c)
        db.commit()
        db.refresh(c)
        inv = Investigation(case_id=c.id, status="running")
        db.add(inv)
        db.commit()
        db.refresh(inv)
        state = await agent.run_investigation(vars_c(c))
        correct = (state["diagnosis"] or {}).get("root_cause") == sc["expected_root_cause"]
        grounded = bool(state["evidence"]) and state["confidence"] > 0
        tool_ok = all(t in " ".join(state["tool_calls"]) for t in ["log_search", "doc_search"])
        # verify remediation
        v_ok = False
        if correct:
            inv.diagnosis = state["diagnosis"]
            inv.recommendation = state["recommendation"]
            inv.classification = state["classification"]
            inv.hypotheses = state["hypotheses"]
            inv.steps = state["steps"]
            inv.confidence = state["confidence"]
            inv.status = "approved"
            db.commit()
            await tools.sim_request("POST", f"/sim/remediations/{sc['remediation_action']}")
            method, path, headers = sc["probe"]
            probe = await tools.api_diagnostic(
                method,
                path,
                headers if method == "GET" else {},
                json=headers if method == "POST" else None,
            )
            v_ok = (
                probe["status"] < 400
                and not (sc["id"] == "slow_database_query" and probe["body"].get("took_ms", 0) > 1000)
                and not (sc["id"] == "incorrect_sql_assumption" and probe["body"].get("count") == 0)
            )
        passed = correct and grounded and v_ok
        dur = int((time.time() - start) * 1000)
        diagnosed_rc = (state["diagnosis"] or {}).get("root_cause", "")
        run = EvalRun(scenario_id=sc["id"], root_cause_correct=correct, evidence_grounded=grounded,
                      tool_selection_ok=tool_ok, verification_ok=v_ok, passed=passed, duration_ms=dur,
                      details=f"diagnosed={diagnosed_rc} expected={sc['expected_root_cause']}")
        db.add(run)
        db.commit()
        await tools.sim_request("POST", "/sim/scenarios/reset")
        results.append({
            "scenario_id": sc["id"],
            "passed": passed,
            "root_cause_correct": correct,
            "evidence_grounded": grounded,
            "tool_selection_ok": tool_ok,
            "verification_ok": v_ok,
            "duration_ms": dur,
        })
    return {"results": results, "passed": sum(1 for r in results if r["passed"]), "total": len(results)}

@app.get("/api/evaluations")
def evaluations(db: Session = Depends(get_db)):
    rows = db.query(EvalRun).order_by(EvalRun.created_at.desc()).limit(100).all()
    latest = {}
    for r in rows:
        if r.scenario_id not in latest:
            latest[r.scenario_id] = r
    vals = list(latest.values())
    return {"runs": [{"scenario_id": r.scenario_id, "passed": r.passed, "root_cause_correct": r.root_cause_correct,
                      "evidence_grounded": r.evidence_grounded, "verification_ok": r.verification_ok,
                      "duration_ms": r.duration_ms, "details": r.details} for r in vals],
            "passed": sum(1 for r in vals if r.passed), "total": len(vals)}

@app.get("/api/tools/health")
async def tool_health():
    return {"sim": await tools.sim_request("GET", "/health")}

@app.get("/")
def root(): return FileResponse(STATIC / "landing.html")

@app.get("/dashboard")
def dashboard_page(): return FileResponse(STATIC / "index.html")

app.mount("/static", StaticFiles(directory=STATIC), name="static")
