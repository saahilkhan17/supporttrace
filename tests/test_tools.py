import asyncio

import pytest

from app import sim_main, tools
from app.models import KnowledgeArticle


def test_sql_tool_allows_readonly_select():
    rows = tools.sql_investigation("SELECT email FROM app_users")
    assert any(r["email"] for r in rows)


def test_sql_tool_allows_join_of_allowed_tables():
    rows = tools.sql_investigation(
        "SELECT u.email, o.id, o.status FROM app_users u JOIN app_orders o ON u.email = o.user_email"
    )
    assert len(rows) >= 1
    assert {"email", "id", "status"} == set(rows[0].keys())


def test_sql_tool_allows_limit_and_trailing_semicolon():
    rows = tools.sql_investigation("SELECT id FROM app_orders ORDER BY id LIMIT 1;")
    assert rows == [{"id": 1001}]


def test_sql_tool_case_insensitive_keywords_and_table_names():
    rows = tools.sql_investigation("select ID, EMAIL from APP_USERS limit 2")
    assert len(rows) == 2


def test_sql_tool_allows_quoted_allowed_table():
    rows = tools.sql_investigation('SELECT email FROM "app_users" LIMIT 2')
    assert len(rows) == 2


@pytest.mark.parametrize(
    "bad_query",
    [
        "DELETE FROM app_users",
        "UPDATE app_users SET role='x'",
        "INSERT INTO app_users (id, email, name, role) VALUES (9, 'a@b.com', 'A', 'admin')",
        "DROP TABLE app_users",
        "ALTER TABLE app_users ADD COLUMN x TEXT",
        "TRUNCATE TABLE app_users",
        "CREATE TABLE evil (id INT)",
        "REPLACE INTO app_users (id, email) VALUES (1, 'x')",
        "SELECT * FROM app_users WHERE 'pragma' = 'pragma'",
        "ATTACH DATABASE 'x.db' AS x",
    ],
)
def test_sql_tool_rejects_write_statements(bad_query):
    with pytest.raises(ValueError):
        tools.sql_investigation(bad_query)


def test_sql_tool_rejects_multi_statement():
    with pytest.raises(ValueError):
        tools.sql_investigation("SELECT * FROM app_users; DROP TABLE app_users")


def test_sql_tool_rejects_non_select():
    with pytest.raises(ValueError):
        tools.sql_investigation("WITH cte AS (SELECT 1) SELECT * FROM cte")


@pytest.mark.parametrize(
    "comment_query",
    [
        "SELECT * FROM app_users -- comment",
        "SELECT * FROM app_users /* block */",
        "SELECT * FROM app_users/**/UNION/**/SELECT * FROM cases",
    ],
)
def test_sql_tool_rejects_comments(comment_query):
    with pytest.raises(ValueError):
        tools.sql_investigation(comment_query)


def test_sql_tool_rejects_non_allowlisted_bare_table():
    with pytest.raises(ValueError):
        tools.sql_investigation("SELECT * FROM secrets")


@pytest.mark.parametrize(
    "bypass_query",
    [
        'SELECT * FROM "cases"',
        "SELECT * FROM `cases`",
        "SELECT * FROM [cases]",
        "SELECT * FROM 'cases'",
        "SELECT * FROM main.cases",
        'SELECT * FROM "main"."cases"',
        'SELECT * FROM app_users JOIN "cases" ON 1=1',
        "SELECT * FROM app_users, cases",
        'SELECT * FROM app_users u, "cases" c',
        'SELECT * FROM"cases"',
        "SELECT * FROM`cases`",
        "SELECT * FROM sqlite_master",
    ],
)
def test_sql_tool_rejects_quoted_table_bypass(bypass_query):
    with pytest.raises(ValueError):
        tools.sql_investigation(bypass_query)


@pytest.mark.parametrize(
    "subquery",
    [
        "SELECT * FROM (SELECT * FROM cases)",
        'SELECT * FROM app_users WHERE id IN (SELECT 1 FROM "cases")',
        "SELECT (SELECT sql FROM sqlite_master) FROM app_users",
    ],
)
def test_sql_tool_rejects_subquery_non_allowlisted_table(subquery):
    with pytest.raises(ValueError):
        tools.sql_investigation(subquery)


def test_doc_search_ranks_best_match_first():
    hits = tools.doc_search("401 token expired")
    assert hits
    assert "token" in hits[0]["excerpt"].lower()
    scores = [h["score"] for h in hits]
    assert scores == sorted(scores, reverse=True)


def test_doc_search_empty_or_unmatched_query():
    assert tools.doc_search("") == []
    assert tools.doc_search("zzzznonexistentwordqqq") == []


def test_doc_search_includes_verified_knowledge_articles(db_setup):
    db_setup.add(
        KnowledgeArticle(
            title="Custom quantum timeout fix",
            symptoms="quantum widget hangs",
            root_cause="quantum cache drift",
            verified_resolution="Flush the quantum cache and restart workers",
        )
    )
    db_setup.commit()
    hits = tools.doc_search("quantum cache drift", db=db_setup)
    assert any(h["source"] == "verified-knowledge" and "quantum" in h["title"].lower() for h in hits)


def test_doc_search_limits_to_five_results():
    hits = tools.doc_search("401 500 404 429 422 403 503 504 409 webhook sql slow")
    assert len(hits) <= 5


def test_sim_request_health_and_not_found():
    ok = asyncio.run(tools.sim_request("GET", "/health"))
    assert ok["status"] == 200
    assert ok["body"]["status"] == "ok"
    missing = asyncio.run(tools.sim_request("GET", "/does-not-exist"))
    assert missing["status"] == 404


def test_log_search_filters_by_level_code_and_query():
    sim_main.activate("invalid_api_auth")
    sim_main.activate("api_rate_limiting")
    errors = asyncio.run(tools.log_search(level="ERROR"))
    assert errors and all(e["level"] == "ERROR" for e in errors)
    by_code = asyncio.run(tools.log_search(error_code="rate_limited"))
    assert len(by_code) == 1
    by_q = asyncio.run(tools.log_search(q="prod-7"))
    assert len(by_q) == 2


def test_api_diagnostic_get_and_post():
    get_res = asyncio.run(tools.api_diagnostic("GET", "/v1/orders/1001"))
    assert get_res["status"] == 200
    assert get_res["body"]["id"] == 1001
    post_res = asyncio.run(tools.api_diagnostic("POST", "/v1/payments", json={"amount_cents": 1000}))
    assert post_res["status"] == 200
    assert post_res["body"]["status"] == "created"
