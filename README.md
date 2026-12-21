# SupportTrace

AI-assisted technical support investigation platform. It accepts a support
case, gathers real evidence from logs, APIs, PostgreSQL and documentation,
forms hypotheses, and only names a root cause that the collected evidence
supports. An engineer approves the diagnosis and the resolution; the fix is
applied to a simulated app and verified by a repeatable probe before the
case can be marked resolved and saved as verified knowledge.

## Run with Docker Compose (recommended)

```bash
docker compose up --build
```

Open http://localhost:8000 — PostgreSQL, the backend and the simulated SaaS
app (http://localhost:8001/health) all start together.

## Run locally without Docker

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Locally the backend talks to the simulated app in-process (SQLite is used
for storage), so a second server is not needed. Set `SIM_BASE_URL` to point
at a separately running `uvicorn app.sim_main:app --port 8001` instead.

## Try it

1. **Cases** — pick a reproducible scenario (e.g. "Expired access token"),
   create the case. This activates that failure in the simulated app.
2. **Investigation** — run the investigation. Watch hypotheses, tool calls,
   evidence and the step trace. Confidence is computed from supporting vs
   contradicting evidence, never from a model's self-report.
3. **Review** — approve the diagnosis, then approve the resolution. The
   predefined fix is applied to the simulated app and its probe re-run;
   only a passing probe marks the case resolved and writes a knowledge
   article.
4. **Evaluation** — run all 15 scenarios end to end and see root-cause
   accuracy, evidence grounding and verification results.

## Architecture

- `app/main.py` — cases, investigations, human review, verification,
  knowledge base, dashboard, evaluation API.
- `app/agent.py` — LangGraph workflow: classify → plan → hypothesise →
  collect → analyse → diagnose → recommend → human review. Reports
  "insufficient evidence" instead of guessing.
- `app/tools.py` — the only tools the agent has: log search, API
  diagnostics, allow-listed read-only SQL (writes/multi-statements rejected),
  documentation/verified-knowledge search. No shell access.
- `app/sim_main.py` — simulated SaaS app with 15 activatable failure
  scenarios and structured logs with correlation IDs.
- `app/scenarios.py` — scenario definitions, ground-truth root causes,
  remediations, verification probes and the troubleshooting document corpus.
- `app/static/` — dashboard (Overview, Cases, Investigation, Knowledge,
  Evaluation).

No LLM API key is required: the evidence engine is deterministic, which
keeps evaluation reproducible. The LangGraph state and tool-call tracking
are structured so an LLM classifier/planner can be dropped into the same
nodes later without changing the tools, evidence ledger or verification.

## Tests

```bash
python -m pytest tests -q
```
