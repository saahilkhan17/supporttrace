# Contributing to SupportTrace

Thank you for contributing to SupportTrace. This project runs offline without external LLM keys using SQLite and an in-process simulated SaaS application.

## Setup

Create a Python 3.12 virtual environment and install development dependencies:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Running Tests, Coverage, and Linting

```bash
# Run the full test suite
python -m pytest tests -q

# Run tests with coverage report
python -m pytest tests -q --cov=app --cov-report=term-missing

# Lint source, tests, and scripts
ruff check app tests scripts

# Run the offline demo seed script
python scripts/seed_demo.py
```

All tests run offline against the in-process simulated SaaS app via `httpx.ASGITransport` and use `asyncio.run(...)`.

## Project Layout

- `app/main.py` — FastAPI API routes, lifespan startup/seed, and evaluation runner
- `app/agent.py` — Deterministic LangGraph investigation workflow and evidence matching
- `app/tools.py` — Controlled diagnostic tools (`log_search`, `api_diagnostic`, `sql_investigation`, `doc_search`)
- `app/scenarios.py` — 15 reproducible failure scenarios (`SCENARIOS`, `BY_ID`, `BY_ERROR`) and troubleshooting `DOCS`
- `app/sim_main.py` — Simulated SaaS FastAPI app with activatable failure modes and remediations
- `app/models.py` — SQLAlchemy ORM models
- `app/db.py` — Database engine and session setup (SQLite default via `DATABASE_URL`)
- `scripts/seed_demo.py` — Offline seed and sample investigation demo script
- `tests/` — Pytest suite covering agent, tools, scenarios, API, simulator, and all 15 scenario evaluations

## Adding a New Scenario

1. Add the scenario dict to `SCENARIOS` in `app/scenarios.py` with a unique `id`, `error_code`, `remediation_action`, and `probe` tuple `(method, path, headers_or_body)`.
2. Add a matching troubleshooting entry to `DOCS` in `app/scenarios.py` if needed.
3. Add a seeded log entry in `SEED_LOGS`, activation behavior (if stateful) in `activate()`, remediation handling in `remediate()`, and endpoint failure behavior in `app/sim_main.py`.
4. Add or update probe keywords in `PROBES` (and `classify()` if applicable) in `app/agent.py`.
5. Update scenario count assertions in `tests/test_scenarios.py` and `tests/test_evaluations.py`, then add targeted simulator tests in `tests/test_sim.py`.

## Pull Requests

- Keep changes focused and preserve existing API routes and response shapes.
- Do not add runtime dependencies to `requirements.txt` unless required in production; dev/test tools belong in `requirements-dev.txt`.
- Ensure `ruff check app tests scripts` and `python -m pytest tests -q` pass before opening a PR.
