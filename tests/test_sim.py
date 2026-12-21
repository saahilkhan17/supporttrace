from app.scenarios import SCENARIOS


def test_sim_health_and_ready(sim_client):
    h = sim_client.get("/health")
    assert h.status_code == 200
    assert h.json() == {"status": "ok", "active_scenarios": []}
    r = sim_client.get("/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ready"}


def test_sim_ready_503_when_dependency_unavailable(sim_client):
    sim_client.post("/sim/scenarios/service_dependency_unavailable/activate")
    r = sim_client.get("/ready")
    assert r.status_code == 503
    assert r.json()["error"] == "dependency_unavailable"


def test_sim_activate_unknown_scenario_404(sim_client):
    res = sim_client.post("/sim/scenarios/unknown_scenario/activate")
    assert res.status_code == 404
    assert res.json()["error"] == "unknown scenario"


def test_sim_remediate_unknown_action_404(sim_client):
    res = sim_client.post("/sim/remediations/unknown_remediation")
    assert res.status_code == 404
    assert res.json()["error"] == "unknown remediation"


def test_sim_remediate_all_known_actions(sim_client):
    for sc in SCENARIOS:
        assert sim_client.post(f"/sim/scenarios/{sc['id']}/activate").status_code == 200
        res = sim_client.post(f"/sim/remediations/{sc['remediation_action']}")
        assert res.status_code == 200
        assert sc["id"] not in res.json()["active"]


def test_sim_logs_filtering(sim_client):
    sim_client.post("/sim/scenarios/invalid_api_auth/activate")
    sim_client.post("/sim/scenarios/api_rate_limiting/activate")
    all_logs = sim_client.get("/sim/logs").json()
    assert all_logs["count"] == 2
    warns = sim_client.get("/sim/logs", params={"level": "warn"}).json()
    assert warns["count"] == 1 and warns["logs"][0]["error_code"] == "rate_limited"
    by_code = sim_client.get("/sim/logs", params={"error_code": "invalid_api_key"}).json()
    assert by_code["count"] == 1
    rid = by_code["logs"][0]["request_id"]
    by_rid = sim_client.get("/sim/logs", params={"request_id": rid}).json()
    assert by_rid["count"] == 1
    by_q = sim_client.get("/sim/logs", params={"q": "bucket"}).json()
    assert by_q["count"] == 1


def test_sim_users_me_healthy_vs_invalid_api_key(sim_client):
    assert sim_client.get("/v1/users/me", headers={"x-api-key": "valid-key-123"}).status_code == 200
    sim_client.post("/sim/scenarios/invalid_api_auth/activate")
    res = sim_client.get("/v1/users/me", headers={"x-api-key": "wrong"})
    assert res.status_code == 401
    assert res.json()["error"] == "invalid_api_key"


def test_sim_users_me_expired_token_and_rate_limit(sim_client):
    sim_client.post("/sim/scenarios/expired_access_token/activate")
    exp = sim_client.get("/v1/users/me", headers={"Authorization": "Bearer old-token"})
    assert exp.status_code == 401
    assert exp.json()["error"] == "token_expired"
    sim_client.post("/sim/scenarios/reset")
    sim_client.post("/sim/scenarios/api_rate_limiting/activate")
    rl = sim_client.get("/v1/users/me", headers={"x-api-key": "valid-key-123"})
    assert rl.status_code == 429
    assert rl.json()["error"] == "rate_limited"


def test_sim_payments_healthy_vs_missing_env_and_validation(sim_client):
    assert sim_client.post("/v1/payments", json={"amount_cents": 1000}).status_code == 200
    bad = sim_client.post("/v1/payments", json={"amount_cents": -10})
    assert bad.status_code == 422
    assert bad.json()["error"] == "validation_failed"
    sim_client.post("/sim/scenarios/missing_env_var/activate")
    err = sim_client.post("/v1/payments", json={"amount_cents": 1000})
    assert err.status_code == 500
    assert err.json()["error"] == "missing_config"


def test_sim_orders_healthy_vs_timeout_and_missing(sim_client):
    assert sim_client.get("/v1/orders/1001").status_code == 200
    assert sim_client.get("/v1/orders/2002").status_code == 200
    sim_client.post("/sim/scenarios/missing_db_record/activate")
    assert sim_client.get("/v1/orders/2002").status_code == 404
    sim_client.post("/sim/scenarios/db_connection_timeout/activate")
    assert sim_client.get("/v1/orders/1001").status_code == 500


def test_sim_admin_report_healthy_vs_forbidden_and_sql_case(sim_client):
    ok = sim_client.get("/v1/admin/user-report", headers={"x-user-role": "admin"})
    assert ok.status_code == 200 and ok.json()["count"] == 1
    assert sim_client.get("/v1/admin/user-report", headers={"x-user-role": "customer"}).status_code == 403
    sim_client.post("/sim/scenarios/incorrect_sql_assumption/activate")
    zero = sim_client.get("/v1/admin/user-report", headers={"x-user-role": "admin"})
    assert zero.status_code == 200 and zero.json()["count"] == 0
    sim_client.post("/sim/scenarios/permission_failure/activate")
    assert sim_client.get("/v1/admin/user-report", headers={"x-user-role": "admin"}).status_code == 403


def test_sim_shipping_quote_healthy_vs_timeout(sim_client):
    assert sim_client.get("/v1/shipping/quote").status_code == 200
    sim_client.post("/sim/scenarios/external_service_timeout/activate")
    res = sim_client.get("/v1/shipping/quote")
    assert res.status_code == 504
    assert res.json()["error"] == "external_timeout"


def test_sim_search_healthy_vs_slow_query(sim_client):
    fast = sim_client.get("/v1/search", params={"q": "shoe"})
    assert fast.status_code == 200 and fast.json()["took_ms"] < 1000
    sim_client.post("/sim/scenarios/slow_database_query/activate")
    slow = sim_client.get("/v1/search", params={"q": "shoe"})
    assert slow.status_code == 200 and slow.json()["took_ms"] > 1000


def test_sim_notifications_healthy_vs_unavailable(sim_client):
    assert sim_client.get("/v1/notifications").status_code == 200
    sim_client.post("/sim/scenarios/service_dependency_unavailable/activate")
    assert sim_client.get("/v1/notifications").status_code == 503


def test_sim_create_user_duplicate_and_idempotency(sim_client):
    r1 = sim_client.post(
        "/v1/users",
        json={"email": "fresh@example.com", "name": "Fresh"},
        headers={"idempotency-key": "k-1"},
    )
    assert r1.status_code == 200
    replay = sim_client.post(
        "/v1/users",
        json={"email": "fresh@example.com", "name": "Fresh"},
        headers={"idempotency-key": "k-1"},
    )
    assert replay.status_code == 200 and replay.json() == r1.json()
    dup = sim_client.post("/v1/users", json={"email": "fresh@example.com", "name": "Fresh"})
    assert dup.status_code == 409


def test_sim_webhook_healthy_vs_invalid_signature(sim_client):
    assert sim_client.post("/v1/webhooks/payment", json={"event": "payment.succeeded"}).status_code == 200
    sim_client.post("/sim/scenarios/webhook_signature/activate")
    bad = sim_client.post("/v1/webhooks/payment", json={"event": "payment.succeeded"})
    assert bad.status_code == 400
    good = sim_client.post(
        "/v1/webhooks/payment",
        json={"event": "payment.succeeded"},
        headers={"x-webhook-signature": "valid-signature"},
    )
    assert good.status_code == 200


def test_sim_checkout_healthy_vs_flag_disabled(sim_client):
    assert sim_client.get("/v1/checkout").status_code == 200
    sim_client.post("/sim/scenarios/feature_flag_disabled/activate")
    assert sim_client.get("/v1/checkout").status_code == 503


def test_sim_reset_restores_defaults(sim_client):
    sim_client.post("/sim/scenarios/missing_db_record/activate")
    sim_client.post("/sim/scenarios/feature_flag_disabled/activate")
    assert sim_client.get("/v1/orders/2002").status_code == 404
    assert sim_client.get("/v1/checkout").status_code == 503
    res = sim_client.post("/sim/scenarios/reset")
    assert res.status_code == 200 and res.json() == {"reset": True}
    assert sim_client.get("/health").json()["active_scenarios"] == []
    assert sim_client.get("/v1/orders/2002").status_code == 200
    assert sim_client.get("/v1/checkout").status_code == 200
    assert sim_client.get("/sim/logs").json()["count"] == 0
