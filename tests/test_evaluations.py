import asyncio

import pytest

from app import agent, tools
from app.scenarios import SCENARIOS


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s["id"])
def test_scenario_investigate_and_verify_remediation(scenario):
    async def _run():
        await tools.sim_request("POST", "/sim/scenarios/reset")
        await tools.sim_request("POST", f"/sim/scenarios/{scenario['id']}/activate")
        case = {
            "title": scenario["title"],
            "description": scenario["symptom"],
            "severity": scenario["severity"],
            "category": scenario["category"],
            "scenario_id": scenario["id"],
        }
        state = await agent.run_investigation(case)
        assert (state["diagnosis"] or {}).get("root_cause") == scenario["expected_root_cause"]
        assert state["confidence"] > 0
        assert state["evidence"]

        await tools.sim_request("POST", f"/sim/remediations/{scenario['remediation_action']}")
        method, path, headers = scenario["probe"]
        probe = await tools.api_diagnostic(
            method,
            path,
            headers if method == "GET" else {},
            json=headers if method == "POST" else None,
        )
        assert probe["status"] < 400
        if scenario["id"] == "slow_database_query":
            assert probe["body"].get("took_ms", 0) <= 1000
        if scenario["id"] == "incorrect_sql_assumption":
            assert probe["body"].get("count") != 0

    asyncio.run(_run())


def test_evaluations_run_endpoint_passes_all_15(client):
    res = client.post("/api/evaluations/run")
    assert res.status_code == 200
    data = res.json()
    assert data["passed"] == 15
    assert data["total"] == 15
    assert len(data["results"]) == 15
    assert all(r["passed"] for r in data["results"])
    latest = client.get("/api/evaluations").json()
    assert latest["passed"] == 15
    assert latest["total"] == 15
