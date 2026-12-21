"""Simulated SaaS application with reproducible, activatable failures.

Run standalone: uvicorn app.sim_main:app --port 8001
In single-process local dev the backend imports this app and talks to it
through httpx ASGITransport, so no second server (or Docker) is needed.
"""
import time
import uuid

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

from .scenarios import BY_ID

app = FastAPI(title="SupportTrace Simulated SaaS")
state = {
    "active": set(), "config": {}, "flags": {"checkout": True},
    "orders": {1001: {"id": 1001, "status": "paid"}, 2002: {"id": 2002, "status": "paid"}},
    "users": [{"email": "ADMIN@EXAMPLE.COM", "name": "Admin"}],
    "logs": [], "rate_hits": 0, "idempotency": {},
}
SEED_LOGS = {
 "invalid_api_auth": [("ERROR", "invalid_api_key", "Authentication failed: api key not recognised (key_id=prod-7)")],
 "expired_access_token": [("ERROR", "token_expired", "Bearer token expired at 09:12:44, exp claim in the past")],
 "missing_env_var": [
     ("ERROR", "missing_config", "PAYMENT_GATEWAY_API_KEY is not set; aborting payment creation"),
 ],
 "db_connection_timeout": [
     ("ERROR", "db_connection_timeout", "psycopg2 OperationalError: connection to primary timed out after 30000ms"),
 ],
 "missing_db_record": [("ERROR", "order_not_found", "SELECT from orders where id=2002 returned 0 rows")],
 "incorrect_sql_assumption": [
     ("WARN", "sql_case_mismatch", "Report query lower(email)=lower(?) returned 0 rows; stored emails are uppercase"),
 ],
 "api_rate_limiting": [("WARN", "rate_limited", "Rate limit exceeded for client prod-7: 100 req/min bucket empty")],
 "external_service_timeout": [
     ("ERROR", "external_timeout", "Shipping provider read timeout after 10000ms on /quote"),
 ],
 "invalid_request_payload": [
     ("WARN", "validation_failed", "Validation failed: amount_cents must be positive (got -5)"),
 ],
 "permission_failure": [
     ("ERROR", "forbidden", "Principal role=customer attempted admin action /v1/admin/user-report"),
 ],
 "slow_database_query": [
     (
         "WARN",
         "slow_query",
         "Slow query detected: SELECT * FROM products WHERE name ILIKE '%shoe%' took 2840ms (seq scan)",
     ),
 ],
 "service_dependency_unavailable": [
     ("ERROR", "dependency_unavailable", "Notification provider connection refused: dependency unavailable"),
 ],
 "duplicate_key": [
     ("ERROR", "duplicate_email", "UniqueViolation: duplicate key value violates unique constraint users_email_key"),
 ],
 "webhook_signature": [
     ("ERROR", "invalid_webhook_signature", "HMAC verification failed for webhook event payment.succeeded"),
 ],
 "feature_flag_disabled": [
     ("WARN", "feature_flag_disabled", "Feature flag checkout_enabled=false; rejecting checkout requests"),
 ],
}

def log(level, error_code, message, request_id=None):
    entry = {"id": len(state["logs"]) + 1, "level": level, "error_code": error_code,
             "message": message, "request_id": request_id or f"req-{uuid.uuid4().hex[:8]}",
             "correlation_id": f"corr-{uuid.uuid4().hex[:8]}", "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    state["logs"].append(entry)
    return entry

def err(status, code, message, request_id=None):
    log("ERROR", code, message, request_id)
    return JSONResponse(status_code=status, content={"error": code, "message": message, "request_id": request_id})

def reset():
    state.update(active=set(), config={}, flags={"checkout": True},
                 orders={1001: {"id": 1001, "status": "paid"}, 2002: {"id": 2002, "status": "paid"}},
                 users=[{"email": "ADMIN@EXAMPLE.COM", "name": "Admin"}], logs=[], rate_hits=0, idempotency={})
    # The missing-record scenario physically removes order 2002 until remediated.
    state["orders"][2002] = {"id": 2002, "status": "paid"}

@app.get("/health")
def health(): return {"status": "ok", "active_scenarios": sorted(state["active"])}

@app.get("/ready")
def ready():
    if "service_dependency_unavailable" in state["active"]:
        return JSONResponse(status_code=503, content={"error": "dependency_unavailable"})
    return {"status": "ready"}

@app.post("/sim/scenarios/{sid}/activate")
def activate(sid: str):
    if sid not in BY_ID:
        return JSONResponse(status_code=404, content={"error": "unknown scenario"})
    if sid == "missing_db_record":
        state["orders"].pop(2002, None)
    if sid == "feature_flag_disabled":
        state["flags"]["checkout"] = False
    if sid == "api_rate_limiting":
        state["rate_hits"] = 100
    state["active"].add(sid)
    for level, code, msg in SEED_LOGS.get(sid, []):
        log(level, code, msg)
    return {"activated": sid, "active": sorted(state["active"])}

@app.post("/sim/scenarios/reset")
def reset_endpoint():
    reset()
    return {"reset": True}

@app.post("/sim/remediations/{action}")
def remediate(action: str):
    a = state["active"]
    if action == "rotate_api_key":
        state["config"]["api_key"] = "valid-key-123"
        a.discard("invalid_api_auth")
    elif action == "refresh_token":
        state["config"]["token"] = "valid-token"
        a.discard("expired_access_token")
    elif action == "set_payment_config":
        state["config"]["PAYMENT_GATEWAY_API_KEY"] = "sk_test_set"
        a.discard("missing_env_var")
    elif action == "restore_db_connection":
        a.discard("db_connection_timeout")
    elif action == "seed_order":
        state["orders"][2002] = {"id": 2002, "status": "paid"}
        a.discard("missing_db_record")
    elif action == "fix_query_case":
        state["config"]["report_case_insensitive"] = True
        a.discard("incorrect_sql_assumption")
    elif action == "reset_rate_limiter":
        state["rate_hits"] = 0
        a.discard("api_rate_limiting")
    elif action == "restore_external_service":
        a.discard("external_service_timeout")
    elif action == "correct_payload":
        a.discard("invalid_request_payload")
    elif action == "grant_permission":
        a.discard("permission_failure")
    elif action == "add_index":
        a.discard("slow_database_query")
    elif action == "restart_dependency":
        a.discard("service_dependency_unavailable")
    elif action == "use_idempotency_key":
        a.discard("duplicate_key")
    elif action == "configure_webhook_secret":
        state["config"]["webhook_secret"] = "valid-signature"
        a.discard("webhook_signature")
    elif action == "enable_checkout_flag":
        state["flags"]["checkout"] = True
        a.discard("feature_flag_disabled")
    else:
        return JSONResponse(status_code=404, content={"error": "unknown remediation"})
    log("INFO", "remediation_applied", f"Approved remediation applied: {action}")
    return {"applied": action, "active": sorted(a)}

@app.get("/sim/logs")
def logs(request_id: str = "", level: str = "", q: str = "", error_code: str = ""):
    out = state["logs"]
    if request_id:
        out = [entry for entry in out if entry["request_id"] == request_id]
    if level:
        out = [entry for entry in out if entry["level"] == level.upper()]
    if q:
        out = [entry for entry in out if q.lower() in entry["message"].lower()]
    if error_code:
        out = [entry for entry in out if entry["error_code"] == error_code]
    return {"logs": out[-50:], "count": len(out)}

@app.get("/v1/users/me")
def me(x_api_key: str = Header(""), authorization: str = Header("")):
    rid = f"req-{uuid.uuid4().hex[:8]}"
    if "invalid_api_auth" in state["active"] and x_api_key != state["config"].get("api_key", "valid-key-123"):
        return err(401, "invalid_api_key", "API key not recognised", rid)
    token_expired_active = "expired_access_token" in state["active"] and authorization.startswith("Bearer ")
    if (authorization == "Bearer expired-token" or token_expired_active) and authorization != "Bearer valid-token":
        return err(401, "token_expired", "Access token expired", rid)
    if "api_rate_limiting" in state["active"]:
        return err(429, "rate_limited", "Rate limit exceeded", rid)
    return {"id": 7, "name": "Demo User"}

@app.post("/v1/payments")
async def payments(request: Request):
    rid = f"req-{uuid.uuid4().hex[:8]}"
    body = await request.json()
    if "missing_env_var" in state["active"] and "PAYMENT_GATEWAY_API_KEY" not in state["config"]:
        return err(500, "missing_config", "PAYMENT_GATEWAY_API_KEY is not set", rid)
    if body.get("amount_cents", 0) <= 0:
        return err(422, "validation_failed", "amount_cents must be positive", rid)
    return {"payment_id": "pay-1", "status": "created"}

@app.get("/v1/orders/{oid}")
def order(oid: int):
    rid = f"req-{uuid.uuid4().hex[:8]}"
    if "db_connection_timeout" in state["active"]:
        return err(500, "db_connection_timeout", "Database connection timed out", rid)
    if oid not in state["orders"]:
        return err(404, "order_not_found", f"Order {oid} not found", rid)
    return state["orders"][oid]

@app.get("/v1/admin/user-report")
def report(x_user_role: str = Header("customer")):
    rid = f"req-{uuid.uuid4().hex[:8]}"
    if x_user_role != "admin":
        return err(403, "forbidden", "Admin role required", rid)
    if "permission_failure" in state["active"]:
        return err(403, "forbidden", "Admin role required", rid)
    if "incorrect_sql_assumption" in state["active"] and not state["config"].get("report_case_insensitive"):
        log("WARN", "sql_case_mismatch", "Report query returned 0 rows due to case-sensitive email match", rid)
        return {"users": [], "count": 0}
    return {"users": state["users"], "count": len(state["users"])}

@app.get("/v1/shipping/quote")
def shipping():
    if "external_service_timeout" in state["active"]:
        return err(504, "external_timeout", "Shipping provider timed out")
    return {"quote": 1299, "currency": "USD"}

@app.get("/v1/search")
def search(q: str = ""):
    if "slow_database_query" in state["active"]:
        log("WARN", "slow_query", f"Slow query: search '{q}' took 2840ms (seq scan)")
        return {"results": ["shoe-1"], "took_ms": 2840}
    return {"results": ["shoe-1"], "took_ms": 42}

@app.get("/v1/notifications")
def notifications():
    if "service_dependency_unavailable" in state["active"]:
        return err(503, "dependency_unavailable", "Notification service dependency unavailable")
    return {"notifications": []}

@app.post("/v1/users")
async def create_user(request: Request):
    body = await request.json()
    rid = f"req-{uuid.uuid4().hex[:8]}"
    idem = request.headers.get("idempotency-key", "")
    if idem and idem in state["idempotency"]:
        return state["idempotency"][idem]
    email_exists = any(u["email"].lower() == body.get("email", "").lower() for u in state["users"])
    is_dup_scenario = "duplicate_key" in state["active"] and body.get("email") == "dup@example.com"
    if email_exists or is_dup_scenario:
        return err(409, "duplicate_email", "Email already registered", rid)
    user = {"id": 99, "email": body.get("email")}
    state["users"].append({"email": (body.get("email") or "").upper(), "name": body.get("name", "")})
    if idem:
        state["idempotency"][idem] = user
    return user

@app.post("/v1/webhooks/payment")
async def webhook(request: Request):
    sig = request.headers.get("x-webhook-signature", "")
    if "webhook_signature" in state["active"] and sig != "valid-signature":
        return err(400, "invalid_webhook_signature", "Invalid webhook signature")
    return {"received": True}

@app.get("/v1/checkout")
def checkout():
    if not state["flags"]["checkout"]:
        return err(503, "feature_flag_disabled", "Checkout is disabled")
    return {"checkout": "available"}
