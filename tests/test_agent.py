import asyncio

import pytest

from app.agent import (
    build_graph,
    classify,
    hypothesis_templates,
    match_evidence_to_scenario,
    persist_evidence,
    run_investigation,
)
from app.db import SessionLocal
from app.models import Case, Evidence, Investigation
from app.sim_main import activate, reset


def test_classify_authentication():
    assert classify("Users get 401 token expired") == "Authentication"
    assert classify("API key rejected on login") == "Authentication"


def test_classify_database():
    assert classify("GET order returns database timeout") == "Database"
    assert classify("SQL report missing record") == "Database"


def test_classify_configuration():
    assert classify("Checkout disabled with HTTP 500 after config change") == "Configuration"


def test_classify_api():
    assert classify("Endpoint returns 429 on request") == "API"
    assert classify("422 validation problem") == "API"


def test_classify_performance():
    assert classify("Search takes several seconds and is slow") == "Performance"


def test_classify_fallback():
    assert classify("Something completely unrecognised happened") == "General / API"


def test_hypothesis_templates_default():
    hyps = hypothesis_templates("API", "Standard error message")
    assert len(hyps) == 4
    assert [h["id"] for h in hyps] == ["H1", "H2", "H3", "H4"]
    assert all("text" in h and h["text"] for h in hyps)


def test_hypothesis_templates_slow_variant():
    hyps = hypothesis_templates("Performance", "Product search is slow and takes several seconds")
    assert len(hyps) == 4
    assert hyps[0]["id"] == "H0"
    assert "index" in hyps[0]["text"].lower()


@pytest.mark.parametrize(
    ("error_code", "scenario_id"),
    [
        ("token_expired", "expired_access_token"),
        ("invalid_api_key", "invalid_api_auth"),
        ("missing_config", "missing_env_var"),
        ("order_not_found", "missing_db_record"),
        ("duplicate_email", "duplicate_key"),
        ("feature_flag_disabled", "feature_flag_disabled"),
    ],
)
def test_match_evidence_error_codes(error_code, scenario_id):
    ev = [{"content": f'HTTP 400 {{"error": "{error_code}"}}'}]
    sc, code = match_evidence_to_scenario(ev)
    assert code == error_code
    assert sc is not None and sc["id"] == scenario_id


def test_match_evidence_bracketed_log_format():
    ev = [{"content": "[rate_limited] Rate limit exceeded"}]
    sc, code = match_evidence_to_scenario(ev)
    assert code == "rate_limited"
    assert sc is not None and sc["id"] == "api_rate_limiting"


def test_match_evidence_slow_query_signature():
    ev = [{"content": 'HTTP 200 in 2840ms: {"results": ["shoe-1"], "took_ms": 2840}'}]
    sc, code = match_evidence_to_scenario(ev)
    assert code == "slow_query"
    assert sc is not None and sc["id"] == "slow_database_query"


def test_match_evidence_insufficient_returns_none():
    sc, code = match_evidence_to_scenario([{"content": "nothing relevant"}])
    assert sc is None
    assert code is None


def test_build_graph_compiles_and_invokes():
    graph = build_graph()
    result = graph.invoke(
        {
            "case": {"title": "Test", "description": "Desc"},
            "classification": "API",
            "hypotheses": [],
            "evidence": [],
            "steps": [],
            "tool_calls": [],
            "diagnosis": {},
            "recommendation": {},
            "confidence": 0.0,
        }
    )
    assert result["classification"] == "API"


def test_run_investigation_end_to_end_auth_scenario():
    reset()
    activate("expired_access_token")
    case = {
        "title": "Users logged out with token expired error",
        "description": "Users see HTTP 401 access token expired calling GET /v1/users/me.",
    }
    state = asyncio.run(run_investigation(case))
    assert state["classification"] == "Authentication"
    assert state["diagnosis"]["scenario_id"] == "expired_access_token"
    assert state["diagnosis"]["error_code"] == "token_expired"
    assert 0.55 <= state["confidence"] <= 0.97
    assert state["evidence"]
    assert "log_search" in state["tool_calls"]
    assert "doc_search" in state["tool_calls"]
    assert any(s["node"] == "human_review" for s in state["steps"])


def test_run_investigation_end_to_end_slow_query_scenario():
    reset()
    activate("slow_database_query")
    case = {
        "title": "Product search is very slow",
        "description": "GET /v1/search?q=shoe takes several seconds to respond.",
    }
    state = asyncio.run(run_investigation(case))
    assert state["diagnosis"]["scenario_id"] == "slow_database_query"
    assert state["diagnosis"]["error_code"] == "slow_query"
    assert state["confidence"] > 0
    assert state["recommendation"]["remediation_action"] == "add_index"


def test_run_investigation_insufficient_evidence():
    reset()
    case = {
        "title": "Vague complaint",
        "description": "Something feels slightly off with nothing matching.",
    }
    state = asyncio.run(run_investigation(case))
    assert state["confidence"] == 0.0
    assert "Insufficient evidence" in state["diagnosis"]["root_cause"]
    assert state["recommendation"]["remediation_action"] is None


def test_persist_evidence_stores_rows_and_returns_ids(db_setup):
    db = SessionLocal()
    try:
        case = Case(title="T", description="D")
        db.add(case)
        db.commit()
        db.refresh(case)
        inv = Investigation(case_id=case.id, status="running")
        db.add(inv)
        db.commit()
        db.refresh(inv)
        ev_items = [
            {
                "type": "log",
                "source": "sim",
                "content": "[token_expired] expired",
                "stance": "supports",
                "hypothesis_id": "H1",
                "request_id": "req-1",
            },
            {
                "type": "doc",
                "source": "guide",
                "content": "401 troubleshooting",
                "stance": "neutral",
            },
        ]
        ids = persist_evidence(inv.id, case.id, ev_items)
        assert len(ids) == 2
        stored = db.query(Evidence).filter_by(investigation_id=inv.id).all()
        assert len(stored) == 2
        assert {e.id for e in stored} == set(ids)
        assert {e.request_id for e in stored} == {"req-1", None}
    finally:
        db.close()
