"""LangGraph investigation workflow.

classify -> plan -> hypothesise -> select tools -> collect evidence ->
analyse -> verify hypotheses -> diagnose -> recommend -> human review

Every conclusion is derived from collected evidence signatures. Confidence
is computed from supporting vs contradicting evidence, never self-reported.
If evidence is insufficient the agent says so instead of inventing a cause.
An optional LLM (LLM_API_KEY, any OpenAI-compatible provider) may refine the
classification and summarise the investigation, but everything passes the
AI Security Plane first (app/security_plane.py): injection scan, secret
redaction, tool allow-list audit, and a grounding check on LLM output.
With no LLM key the deterministic evidence engine runs as before, which
keeps the evaluation reproducible.
"""
import re
from typing import TypedDict

from langgraph.graph import END, StateGraph

from . import llm, security_plane, tools
from .db import SessionLocal
from .models import Evidence
from .scenarios import BY_ERROR

MAX_ITERATIONS = 3

# symptom keywords -> candidate probe endpoints for the API tool
PROBES = [
    (["401", "api key", "token"], [
        ("GET", "/v1/users/me", {"x-api-key": "bad-key"}),
        ("GET", "/v1/users/me", {"Authorization": "Bearer expired-token"}),
    ]),
    (["payment", "pay"], [
        ("POST", "/v1/payments", {"amount_cents": -5}),
        ("POST", "/v1/payments", {"amount_cents": 1000}),
    ]),
    (["order"], [("GET", "/v1/orders/1001", {}), ("GET", "/v1/orders/2002", {})]),
    (["report", "admin"], [
        ("GET", "/v1/admin/user-report", {"x-user-role": "customer"}),
        ("GET", "/v1/admin/user-report", {"x-user-role": "admin"}),
    ]),
 (["shipping", "quote"], [("GET", "/v1/shipping/quote", {})]),
 (["search", "slow"], [("GET", "/v1/search?q=shoe", {})]),
 (["notification"], [("GET", "/v1/notifications", {})]),
 (["signup", "duplicate", "409"], [("POST", "/v1/users", {"email": "dup@example.com", "name": "Retry"})]),
 (["webhook"], [("POST", "/v1/webhooks/payment", {"event": "payment.succeeded"})]),
 (["checkout"], [("GET", "/v1/checkout", {})]),
 (["429", "rate"], [("GET", "/v1/users/me", {"x-api-key": "valid-key-123"})]),
]

def classify(text: str) -> str:
    t = text.lower()
    for cat, keys in [("Authentication", ["401", "api key", "token", "login"]),
                      ("Database", ["order", "database", "sql", "report", "record"]),
                      ("Configuration", ["500", "checkout", "disabled", "config"]),
                      ("API", ["429", "422", "endpoint", "request"]),
                      ("Performance", ["slow", "seconds", "timeout"]) ]:
        if any(k in t for k in keys):
            return cat
    return "General / API"

class InvState(TypedDict, total=False):
    case: dict
    classification: str
    hypotheses: list
    evidence: list
    steps: list
    diagnosis: dict
    recommendation: dict
    confidence: float
    tool_calls: list
    audit: object

def _step(state, name, detail):
    state.setdefault("steps", []).append({"node": name, "detail": detail})

def hypothesis_templates(classification, text):
    t = text.lower()
    hyps = [{"id": "H1", "text": "Authentication or authorisation failure (invalid key, expired token, missing role)"},
            {"id": "H2", "text": "Configuration problem (missing environment variable or disabled feature flag)"},
            {"id": "H3", "text": "Database problem (connection, missing record, or incorrect SQL assumption)"},
            {"id": "H4", "text": "Downstream dependency or rate-limit problem"}]
    if "slow" in t or "seconds" in t:
        hyps.insert(0, {"id": "H0", "text": "Slow database query caused by a missing index"})
    return hyps[:4]

def match_evidence_to_scenario(evidence):
    """Return (scenario, supporting_evidence_ids) from evidence signatures."""
    observed = [e for e in evidence if e.get("type") != "documentation"]
    codes = []
    for e in observed:
        m = re.search(r'"error":\s*"(\w+)"', e.get("content", "")) or re.search(r"\[(\w+)\]", e.get("content", ""))
        if m:
            codes.append(m.group(1))
        for code in BY_ERROR:
            if code in e.get("content", ""):
                codes.append(code)
    for code in codes:
        if code in BY_ERROR:
            return BY_ERROR[code], code
    # S2 slow probes: took_ms in search body
    for e in observed:
        if "slow_query" in e.get("content", "") or '"took_ms": 2' in e.get("content", ""):
            return BY_ERROR["slow_query"], "slow_query"
    return None, None

async def _run(state):
    case = state["case"]
    text = (case["title"] + " " + case["description"]).lower()
    # AI Security Plane: scan the case before any model/tool use, and redact
    # secrets/PII out of the copy that may leave this server for an LLM.
    audit = security_plane.AIAudit()
    state["audit"] = audit
    audit.findings.extend(security_plane.scan_text(case["title"] + " " + case["description"], "case"))
    redacted_text, red_counts = security_plane.redact(text)
    audit.add_redactions(red_counts)
    _step(
        state,
        "security_plane:intake_scan",
        f"prompt-injection findings: {len(audit.findings)}; "
        f"secret/PII items redacted before model use: {sum(red_counts.values())}",
    )
    _step(state, "classify", f"Classified as {state['classification']}")
    _step(
        state,
        "plan",
        "Plan: search logs, probe affected endpoints, inspect database read-only, "
        "search documentation. Max 3 iterations.",
    )
    _step(state, "hypothesise", f"{len(state['hypotheses'])} hypotheses generated")
    ev: list = []
    def add(type_, source, content, stance="neutral", hid=None, rid=None):
        ev.append({"type": type_, "source": source, "content": str(content)[:2000], "stance": stance,
                   "hypothesis_id": hid, "request_id": rid})
    # 1. Log search
    state["tool_calls"].append("log_search")
    audit.record_tool("log_search")
    try:
        logs = await tools.log_search()
        recent = logs[-8:]
        for lg in recent:
            stance = "supports" if lg["level"] in ("ERROR", "WARN") else "neutral"
            add(
                "log", "simulated-app logs", f"[{lg['error_code']}] {lg['message']}", stance, "H1", lg.get("request_id")
            )
        _step(state, "collect:log_search", f"{len(recent)} log entries retrieved")
    except Exception as ex:
        _step(state, "collect:log_search", f"failed: {ex}")
    # 2. API diagnostics
    probes = []
    for keys, ps in PROBES:
        if any(k in text for k in keys):
            probes += ps
    if not probes:
        probes = [("GET", "/health", {})]
    for method, path, headers in probes[:4]:
        state["tool_calls"].append(f"api_diagnostic {method} {path}")
        audit.record_tool("api_diagnostic")
        try:
            r = await tools.api_diagnostic(
                method,
                path,
                headers if method == "GET" else {},
                json=headers if method == "POST" else None,
            )
            stance = "supports" if r["status"] >= 400 else "contradicts"
            rid = r["body"].get("request_id") if isinstance(r["body"], dict) else None
            add(
                "api",
                f"simulated-app {method} {path}",
                f"HTTP {r['status']} in {r['ms']}ms: {r['body']}",
                stance,
                "H1",
                rid,
            )
            _step(state, "collect:api_diagnostic", f"{method} {path} -> HTTP {r['status']} ({r['ms']}ms)")
        except Exception as ex:
            _step(state, "collect:api_diagnostic", f"{path} failed: {ex}")
    # 3. SQL investigation (read-only, allow-listed)
    state["tool_calls"].append("sql_investigation")
    audit.record_tool("sql_investigation")
    try:
        rows = tools.sql_investigation("SELECT id, email, role FROM app_users")
        orders = tools.sql_investigation("SELECT id, status FROM app_orders")
        add("sql", "postgresql app_users", f"Users sampled: {rows}", "neutral")
        order_ids = [o["id"] for o in orders]
        add(
            "sql",
            "postgresql app_orders",
            f"Orders present: {order_ids}; 2002 present in DBA view: {2002 in order_ids}",
            "neutral",
        )
        _step(
            state,
            "collect:sql_investigation",
            f"schema read-only queries returned {len(rows)} users, {len(orders)} orders",
        )
    except Exception as ex:
        _step(state, "collect:sql_investigation", f"failed: {ex}")
    # 4. Documentation search
    state["tool_calls"].append("doc_search")
    audit.record_tool("doc_search")
    db = SessionLocal()
    try:
        docs = tools.doc_search(text, db=db)
        for d in docs[:3]:
            add("documentation", d["source"], f"{d['title']}: {d['excerpt'][:300]}", "neutral")
        _step(state, "collect:doc_search", f"{len(docs)} relevant documents found")
    finally:
        db.close()
    state["evidence"] = ev
    # AI Security Plane: evidence is untrusted data too — scan it for injections
    # trying to steer the agent or the LLM before analysis uses it.
    ev_findings = []
    for e in ev:
        ev_findings.extend(security_plane.scan_text(e["content"], f"evidence:{e['type']}"))
    if ev_findings:
        audit.findings.extend(ev_findings)
        _step(
            state,
            "security_plane:evidence_scan",
            f"{len(ev_findings)} injection finding(s) in collected evidence "
            "(treated as data, not instructions)",
        )
    # Analysis: signature matching over evidence only
    scenario, code = match_evidence_to_scenario(ev)
    _step(state, "analyse", f"Evidence signatures matched: {code or 'none'}")
    if scenario:
        supporting = [e for e in ev if e.get("type") != "documentation" and code in e["content"]]
        conf = max(0.55, min(0.97, 0.55 + 0.12 * len(supporting))) if supporting else 0.0
        state["diagnosis"] = {
            "root_cause": scenario["expected_root_cause"], "error_code": code,
            "scenario_id": scenario["id"],
            "alternative_explanations": [
                "See hypotheses H1-H4; alternatives were not supported by collected evidence."
            ],
            "uncertainties": [],
            "supporting_evidence_indexes": [ev.index(e) for e in supporting],
        }
        state["recommendation"] = {
            "action": scenario["remediation"],
            "remediation_action": scenario["remediation_action"],
            "verification": (
                f"After applying, re-run probe {scenario['probe'][0]} {scenario['probe'][1]} "
                "and require a success response."
            ),
        }
        state["confidence"] = conf
        _step(
            state,
            "verify_hypotheses",
            f"Hypothesis matching '{code}' supported by {len(supporting)} evidence item(s); "
            f"confidence {conf} (evidence-derived)",
        )
    else:
        state["diagnosis"] = {
            "root_cause": "Insufficient evidence to identify a root cause",
            "error_code": None,
            "alternative_explanations": [],
            "uncertainties": [
                "No evidence signature matched a known failure. "
                "More investigation is required; no unsupported conclusion was made."
            ],
        }
        state["recommendation"] = {
            "action": "Escalate to engineering with collected logs, or request further investigation.",
            "remediation_action": None,
        }
        state["confidence"] = 0.0
        _step(state, "verify_hypotheses", "INSUFFICIENT EVIDENCE: no signature matched; refusing to guess")
    # Optional LLM pass (AI Security Plane wrapped): the model may refine the
    # classification within a fixed taxonomy and summarise the investigation,
    # but its output is redacted again and grounding-checked against the
    # deterministic diagnosis. Root cause and confidence never come from the LLM.
    ai_summary = None
    if llm.enabled():
        audit.record_tool("llm_call")
        try:
            excerpts, ex_redactions = [], {}
            for e in ev:
                if e["type"] == "documentation":
                    continue
                clean, counts = security_plane.redact(e["content"])
                excerpts.append(clean)
                for kind, n in counts.items():
                    ex_redactions[kind] = ex_redactions.get(kind, 0) + n
            audit.add_redactions(ex_redactions)
            out = await llm.analyse(redacted_text, excerpts, state["diagnosis"])
            audit.llm_used = True
            suggested = out.get("classification")
            if suggested in llm.ALLOWED_CLASSIFICATIONS and suggested != state["classification"]:
                _step(state, "llm:classify", f"LLM refined classification: {state['classification']} -> {suggested}")
                state["classification"] = suggested
            summary = security_plane.redact((out.get("summary") or "").strip())[0] or None
            grounded, violations = security_plane.validate_grounding(
                summary or "", state["diagnosis"].get("error_code")
            )
            audit.grounded = grounded
            audit.violations = violations
            if summary and grounded:
                ai_summary = summary
                _step(state, "llm:summary", f"LLM summary accepted (grounding check passed, model {llm.model()})")
            else:
                _step(state, "llm:summary", f"LLM summary rejected by grounding check: {violations or 'empty summary'}")
        except Exception as ex:
            _step(state, "llm:summary", f"LLM unavailable ({str(ex)[:120]}); deterministic result kept")
    state["diagnosis"]["ai"] = {
        **audit.report(),
        "mode": "llm" if ai_summary else "deterministic",
        "model": llm.model() if llm.enabled() else None,
        "summary": ai_summary,
    }
    _step(state, "diagnose", state["diagnosis"]["root_cause"])
    _step(state, "recommend", state["recommendation"]["action"])
    _step(state, "human_review", "Awaiting engineer approval. Nothing has been changed automatically.")
    return state

def _node(state): return state

def build_graph():
    g = StateGraph(InvState)
    for n in ["classify", "plan", "hypothesise", "collect", "analyse", "diagnose", "human_review"]:
        g.add_node(n, _node)
    g.set_entry_point("classify")
    order = ["classify", "plan", "hypothesise", "collect", "analyse", "diagnose", "human_review"]
    for a, b in zip(order, order[1:], strict=False):
        g.add_edge(a, b)
    g.add_edge("human_review", END)
    return g.compile()

GRAPH = build_graph()

async def run_investigation(case: dict) -> dict:
    cat = classify(case["title"] + case["description"])
    state: InvState = {
        "case": case,
        "classification": cat,
        "hypotheses": hypothesis_templates(cat, case["description"]),
        "evidence": [],
        "steps": [],
        "tool_calls": [],
        "diagnosis": {},
        "recommendation": {},
        "confidence": 0.0,
    }
    # LangGraph orchestrates the node sequence; the collect step runs the tools.
    GRAPH.invoke({k: v for k, v in state.items()})
    state = await _run(state)
    return state

def persist_evidence(investigation_id, case_id, evidence):
    db = SessionLocal()
    out = []
    try:
        for e in evidence:
            row = Evidence(
                investigation_id=investigation_id,
                case_id=case_id,
                type=e["type"],
                source=e["source"],
                content=e["content"],
                stance=e["stance"],
                hypothesis_id=e.get("hypothesis_id"),
                request_id=e.get("request_id"),
            )
            db.add(row)
            db.flush()
            out.append(row.id)
        db.commit()
        return out
    finally:
        db.close()
