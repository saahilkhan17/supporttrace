"""Seed the default SQLite database and run a sample offline investigation."""

import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from fastapi.testclient import TestClient

    from app.db import Base, SessionLocal, engine
    from app.main import app, seed
    from app.scenarios import BY_ID

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()

    scenario = BY_ID["invalid_api_auth"]
    with TestClient(app) as client:
        case_res = client.post(
            "/api/cases",
            json={
                "title": scenario["title"],
                "description": scenario["symptom"],
                "severity": scenario["severity"],
                "category": scenario["category"],
                "scenario_id": scenario["id"],
            },
        )
        case_res.raise_for_status()
        case = case_res.json()

        inv_res = client.post(f"/api/cases/{case['id']}/investigate")
        inv_res.raise_for_status()
        inv = inv_res.json()

    diagnosis = (inv.get("diagnosis") or {}).get("root_cause", "Unknown")
    confidence = inv.get("confidence", 0.0)
    evidence_count = len(inv.get("evidence") or [])
    print(f"Case ID: {case['id']} (scenario={scenario['id']})")
    print(f"Diagnosis: {diagnosis}")
    print(f"Confidence: {confidence}")
    print(f"Evidence count: {evidence_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
