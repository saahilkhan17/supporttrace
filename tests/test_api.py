from app import sim_main
from app.models import Case, Investigation


def _create_case(client, **overrides):
    payload = {
        "title": "API 401 failure",
        "description": "GET /v1/users/me returns HTTP 401 invalid API key",
        "severity": "High",
        "category": "Authentication",
    }
    payload.update(overrides)
    res = client.post("/api/cases", json=payload)
    assert res.status_code == 201
    return res.json()


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "service": "supporttrace"}


def test_root_page_returns_html(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "<html" in res.text.lower()


def test_root_serves_landing_and_dashboard_route_serves_app(client):
    landing = client.get("/")
    assert "AI Security Plane" in landing.text
    assert 'href="/dashboard"' in landing.text
    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert "Overview" in dash.text
    assert 'id="dashRingCanvas"' in dash.text
    assert 'src="/static/three/dashboard-ring.js"' in dash.text


def test_landing_includes_3d_scenes_and_vendor(client):
    landing = client.get("/")
    assert 'data-testid="commit-graph"' in landing.text
    assert 'id="scatterCanvas"' in landing.text
    assert 'id="ringCanvas"' in landing.text
    assert 'src="/static/three/main.js"' in landing.text
    vendor = client.get("/static/vendor/three.module.min.js")
    assert vendor.status_code == 200 and len(vendor.content) > 100_000


def test_list_scenarios(client):
    res = client.get("/api/scenarios")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list) and len(data) == 15


def test_create_and_get_case(client):
    created = _create_case(client)
    assert created["status"] == "Open"
    assert created["created_at"] is not None
    fetched = client.get(f"/api/cases/{created['id']}")
    assert fetched.status_code == 200
    body = fetched.json()
    assert body["id"] == created["id"]
    assert body["investigations"] == []


def test_get_case_not_found(client):
    res = client.get("/api/cases/nonexistent-id")
    assert res.status_code == 404


def test_list_cases_search_and_status_filters(client):
    c1 = _create_case(client, title="Alpha login outage", description="401 error")
    _create_case(client, title="Beta shipping delay", description="504 timeout")
    client.post(f"/api/cases/{c1['id']}/investigate")

    all_cases = client.get("/api/cases").json()
    assert len(all_cases) == 2
    searched = client.get("/api/cases", params={"q": "shipping"}).json()
    assert len(searched) == 1 and "Beta" in searched[0]["title"]
    open_cases = client.get("/api/cases", params={"status": "Open"}).json()
    assert len(open_cases) == 1
    review_cases = client.get("/api/cases", params={"status": "Awaiting Review"}).json()
    assert len(review_cases) == 1


def test_create_case_with_scenario_id_activates_sim(client):
    _create_case(client, scenario_id="feature_flag_disabled")
    assert "feature_flag_disabled" in sim_main.state["active"]
    assert sim_main.state["flags"]["checkout"] is False


def test_investigate_case_flow(client):
    case = _create_case(client, scenario_id="invalid_api_auth")
    res = client.post(f"/api/cases/{case['id']}/investigate")
    assert res.status_code == 201
    inv = res.json()
    assert inv["status"] == "awaiting_review"
    assert inv["confidence"] > 0
    assert inv["diagnosis"]["scenario_id"] == "invalid_api_auth"
    assert len(inv["evidence"]) > 0
    assert len(inv["steps"]) > 0
    case_after = client.get(f"/api/cases/{case['id']}").json()
    assert case_after["status"] == "Awaiting Review"
    assert len(case_after["investigations"]) == 1


def test_investigate_missing_case_404(client):
    res = client.post("/api/cases/missing-case/investigate")
    assert res.status_code == 404


def test_get_investigation_and_404(client):
    case = _create_case(client)
    inv = client.post(f"/api/cases/{case['id']}/investigate").json()
    res = client.get(f"/api/investigations/{inv['id']}")
    assert res.status_code == 200
    assert res.json()["id"] == inv["id"]
    assert client.get("/api/investigations/missing-inv").status_code == 404


def test_review_approve_diagnosis(client):
    case = _create_case(client, scenario_id="expired_access_token")
    inv = client.post(f"/api/cases/{case['id']}/investigate").json()
    res = client.post(
        f"/api/investigations/{inv['id']}/review",
        json={"action": "approve_diagnosis", "comment": "Looks right"},
    )
    assert res.status_code == 200
    assert res.json()["investigation"]["status"] == "approved"
    assert res.json()["investigation"]["reviews"][-1]["action"] == "approve_diagnosis"


def test_review_reject_resets_case_to_open(client):
    case = _create_case(client)
    inv = client.post(f"/api/cases/{case['id']}/investigate").json()
    res = client.post(
        f"/api/investigations/{inv['id']}/review",
        json={"action": "reject", "comment": "Needs fresh look"},
    )
    assert res.status_code == 200
    assert res.json()["investigation"]["status"] == "rejected"
    assert client.get(f"/api/cases/{case['id']}").json()["status"] == "Open"


def test_review_request_more_sets_investigating(client):
    case = _create_case(client)
    inv = client.post(f"/api/cases/{case['id']}/investigate").json()
    res = client.post(
        f"/api/investigations/{inv['id']}/review",
        json={"action": "request_more", "comment": "Gather more logs"},
    )
    assert res.status_code == 200
    assert res.json()["investigation"]["status"] == "needs_more"
    assert client.get(f"/api/cases/{case['id']}").json()["status"] == "Investigating"


def test_review_escalate_sets_escalated(client):
    case = _create_case(client)
    inv = client.post(f"/api/cases/{case['id']}/investigate").json()
    res = client.post(
        f"/api/investigations/{inv['id']}/review",
        json={"action": "escalate", "comment": "Paging on-call"},
    )
    assert res.status_code == 200
    assert res.json()["investigation"]["status"] == "escalated"
    assert client.get(f"/api/cases/{case['id']}").json()["status"] == "Escalated"


def test_review_unknown_action_422(client):
    case = _create_case(client)
    inv = client.post(f"/api/cases/{case['id']}/investigate").json()
    res = client.post(f"/api/investigations/{inv['id']}/review", json={"action": "bogus"})
    assert res.status_code == 422


def test_review_missing_investigation_404(client):
    res = client.post("/api/investigations/no-such-inv/review", json={"action": "approve_diagnosis"})
    assert res.status_code == 404


def test_approve_resolution_before_approval_409(client):
    case = _create_case(client, scenario_id="missing_env_var")
    inv = client.post(f"/api/cases/{case['id']}/investigate").json()
    res = client.post(f"/api/investigations/{inv['id']}/review", json={"action": "approve_resolution"})
    assert res.status_code == 409


def test_approve_resolution_without_remediation_422(client, db_setup):
    case = Case(title="Mystery", description="No matching signature")
    db_setup.add(case)
    db_setup.commit()
    db_setup.refresh(case)
    inv = Investigation(
        case_id=case.id,
        status="approved",
        diagnosis={"root_cause": "Insufficient evidence"},
        recommendation={"action": "Escalate", "remediation_action": None},
    )
    db_setup.add(inv)
    db_setup.commit()
    db_setup.refresh(inv)
    res = client.post(f"/api/investigations/{inv.id}/review", json={"action": "approve_resolution"})
    assert res.status_code == 422


def test_full_approve_and_verify_creates_knowledge_article(client):
    case = _create_case(
        client,
        title="Checkout unavailable for customers",
        description="GET /v1/checkout returns HTTP 503 checkout is disabled.",
        scenario_id="feature_flag_disabled",
    )
    inv = client.post(f"/api/cases/{case['id']}/investigate").json()
    r1 = client.post(f"/api/investigations/{inv['id']}/review", json={"action": "approve_diagnosis"})
    assert r1.status_code == 200
    r2 = client.post(f"/api/investigations/{inv['id']}/review", json={"action": "approve_resolution"})
    assert r2.status_code == 200
    body = r2.json()
    assert body["verification"]["passed"] is True
    assert body["investigation"]["status"] == "verified"
    assert client.get(f"/api/cases/{case['id']}").json()["status"] == "Resolved"

    kb = client.get("/api/knowledge").json()
    assert len(kb) == 1
    assert kb[0]["source_case_id"] == case["id"]
    assert kb[0]["verification_status"] == "verified"


def test_knowledge_search_filtering(client):
    case = _create_case(
        client,
        title="Checkout unavailable",
        description="GET /v1/checkout returns HTTP 503 checkout is disabled.",
        scenario_id="feature_flag_disabled",
    )
    inv = client.post(f"/api/cases/{case['id']}/investigate").json()
    client.post(f"/api/investigations/{inv['id']}/review", json={"action": "approve_diagnosis"})
    client.post(f"/api/investigations/{inv['id']}/review", json={"action": "approve_resolution"})

    assert len(client.get("/api/knowledge", params={"q": "checkout"}).json()) == 1
    assert client.get("/api/knowledge", params={"q": "nomatchzzz"}).json() == []


def test_dashboard_counts_and_recent_activity(client):
    _create_case(client, title="Open case")
    c2 = _create_case(client, title="Review case")
    client.post(f"/api/cases/{c2['id']}/investigate")
    c3 = _create_case(client, title="Escalated case")
    inv3 = client.post(f"/api/cases/{c3['id']}/investigate").json()
    client.post(f"/api/investigations/{inv3['id']}/review", json={"action": "escalate"})

    dash = client.get("/api/dashboard").json()
    assert dash["total_cases"] == 3
    assert dash["open"] == 1
    assert dash["investigating"] == 1
    assert dash["escalated"] == 1
    assert dash["resolved"] == 0
    assert len(dash["recent_activity"]) == 2
    assert len(dash["latest_steps"]) > 0


def test_evaluations_list_initially_empty(client):
    res = client.get("/api/evaluations")
    assert res.status_code == 200
    assert res.json() == {"runs": [], "passed": 0, "total": 0}


def test_tools_health(client):
    res = client.get("/api/tools/health")
    assert res.status_code == 200
    assert res.json()["sim"]["status"] == 200
    assert res.json()["sim"]["body"]["status"] == "ok"
