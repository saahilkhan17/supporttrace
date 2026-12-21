import pytest
from app import tools
from app.db import Base, engine, SessionLocal
from app.main import seed
from app.models import AppUser
from app.agent import classify, match_evidence_to_scenario

@pytest.fixture(autouse=True)
def db_setup():
    Base.metadata.drop_all(bind=engine); Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try: seed(db)
    finally: db.close()

def test_sql_tool_rejects_writes():
    for bad in ["DELETE FROM app_users", "SELECT * FROM app_users; DROP TABLE app_users",
                "UPDATE app_users SET role='x'", "SELECT * FROM secrets"]:
        with pytest.raises(ValueError):
            tools.sql_investigation(bad)

def test_sql_tool_allows_readonly_select():
    rows = tools.sql_investigation("SELECT email FROM app_users")
    assert any(r["email"] for r in rows)

def test_classification():
    assert classify("Users get 401 token expired") == "Authentication"
    assert classify("GET order returns database timeout") == "Database"

def test_evidence_matching():
    ev = [{"content": 'HTTP 401 {"error": "token_expired"}'}]
    sc, code = match_evidence_to_scenario(ev)
    assert code == "token_expired" and sc["id"] == "expired_access_token"
    sc2, _ = match_evidence_to_scenario([{"content": "nothing relevant"}])
    assert sc2 is None  # insufficient evidence must not guess

def test_doc_search():
    hits = tools.doc_search("401 token expired")
    assert hits and "token" in hits[0]["excerpt"].lower()
