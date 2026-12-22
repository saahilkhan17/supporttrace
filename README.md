# SupportTrace — AI-Powered Technical Support Investigation Platform

<p align="center">
  <strong>Evidence-backed root-cause diagnosis for customer-reported application problems.</strong><br>
  An AI investigation agent that gathers real logs, API responses, database evidence and documentation —
  then stops for human approval before anything is called “fixed”.
</p>

<p align="center">
  <a href="https://github.com/saahilkhan17/supporttrace/actions/workflows/tests.yml"><img src="https://github.com/saahilkhan17/supporttrace/actions/workflows/tests.yml/badge.svg" alt="CI tests"></a>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/LangGraph-agents-1C3C3C" alt="LangGraph">
  <img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL">
  <img src="https://img.shields.io/badge/Evaluation-15%2F15%20scenarios-1f7a4d" alt="15/15 evaluation scenarios passing">
  <img src="https://img.shields.io/badge/coverage-99%25-1f7a4d" alt="99% test coverage">
  <a href="https://supporttrace.vercel.app"><img src="https://img.shields.io/badge/Live%20demo-supporttrace.vercel.app-2ea44f" alt="Live demo"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="MIT License"></a>
</p>

**Live demo:** [https://supporttrace.vercel.app](https://supporttrace.vercel.app) — hosted free on Vercel (serverless, always on). Note: the live instance uses a temporary SQLite database, so cases created there may reset when the instance recycles; the site itself stays up 24×7.

![SupportTrace dashboard](docs/dashboard.png)

## Table of Contents

- [What is SupportTrace?](#what-is-supporttrace)
- [Why it exists](#why-it-exists)
- [Key features](#key-features)
- [How it works](#how-it-works)
- [Quick start](#quick-start)
- [The 15 reproducible failure scenarios](#the-15-reproducible-failure-scenarios)
- [Evaluation results](#evaluation-results)
- [API overview](#api-overview)
- [Architecture](#architecture)
- [Project structure](#project-structure)
- [Tech stack](#tech-stack)
- [Testing](#testing)
- [Contributing](#contributing)
- [Design](#design)
- [Roadmap](#roadmap)
- [License](#license)

## What is SupportTrace?

SupportTrace is an AI-assisted **technical support investigation platform** built with FastAPI, LangGraph and PostgreSQL. A support engineer opens a case, describes the customer problem, and the system investigates it the way a careful engineer would:

1. **Classify** the problem and generate investigation hypotheses.
2. **Collect real evidence** with controlled diagnostic tools — log search, API diagnostics, read-only SQL queries and documentation search.
3. **Diagnose** only what the evidence supports. Confidence is computed from supporting vs contradicting evidence, never from a language model’s self-reported confidence. When evidence is insufficient, the agent says so instead of inventing a root cause.
4. **Recommend** a resolution and wait for a human. Nothing changes automatically.
5. **Verify** the approved fix by applying it to a simulated application and re-running a repeatable probe. Only a passing probe marks the case resolved — and saves it as reusable, verified knowledge.

## Why it exists

Support engineers investigate customer issues across logs, REST APIs, databases, configuration and documentation — repetitive work that AI assistants speed up but can also hallucinate through. SupportTrace combines AI-assisted investigation with controlled tools, an evidence ledger and human validation, so every conclusion is traceable to evidence and every “fix” is proven before it counts.

This project was built as a portfolio piece demonstrating practical **AI agent orchestration, tool integration, evidence grounding, human-in-the-loop review and automated evaluation** — the skills behind modern technical-support engineering.

## Key features

- **Support case management** — create, search and track cases by severity (Critical → Low) and status (Open, Investigating, Awaiting Review, Resolved, Escalated).
- **LangGraph investigation workflow** — classify → plan → hypothesise → collect → analyse → diagnose → recommend → human review, with tool-call tracking, step history and a maximum-iteration budget.
- **Optional LLM + AI Security Plane** — any OpenAI-compatible LLM (OpenAI, Groq, Gemini, OpenRouter, local Ollama) can refine classification and summarise investigations, wrapped by a security plane: prompt-injection scanning of case + evidence, PII/secret redaction before anything reaches the model, tool-call allow-list auditing, and a grounding check that rejects LLM output asserting error codes the evidence didn't support. No key configured = fully deterministic mode (see [AI integration](#ai-integration--the-ai-security-plane)).
- **Controlled diagnostic tools** — log search by request ID/severity/error code, approved HTTP probes against a simulated SaaS app, **allow-listed read-only SQL** (writes and multi-statements are rejected), and troubleshooting-documentation search. No shell access, no destructive operations, ever.
- **Evidence ledger** — every evidence item records its type, source system, timestamp, request ID, extracted content, related hypothesis and whether it supports or contradicts it. Diagnoses link back to evidence IDs.
- **Root-cause reports** — classification, hypotheses considered, tools used, evidence collected, most likely root cause, alternatives, recommended resolution, unresolved uncertainties and escalation suggestions.
- **Human review & approval** — approve/reject the diagnosis, approve the resolution, request further investigation, comment, or escalate.
- **Resolution verification** — the approved fix is applied to the simulated app and its probe re-run; only a passing test resolves the case and writes a knowledge article.
- **Knowledge management** — verified resolutions only (symptoms, root cause, diagnostic steps, evidence, tags, source case). Unverified suggestions never enter the knowledge base.
- **Evaluation harness** — runs all 15 failure scenarios end-to-end and scores root-cause accuracy, evidence grounding, tool selection and verification, with durations.
- **Simulated SaaS environment** — a standalone FastAPI app with structured logs, correlation IDs, health endpoints and 15 activatable failure modes.
- **Dashboard** — overview metrics, case list, investigation workspace (hypotheses, steps, evidence timeline), diagnosis review, knowledge base and evaluation screens.

## How it works

```mermaid
flowchart LR
    A[Support case] --> B[Classify + hypothesise]
    B --> C{LangGraph agent}
    C --> D[Log search]
    C --> E[API diagnostics]
    C --> F[Read-only SQL]
    C --> G[Documentation search]
    D & E & F & G --> H[Evidence ledger]
    H --> I{Evidence supports<br/>a root cause?}
    I -- no --> J[Report insufficient evidence]
    I -- yes --> K[Diagnosis + recommendation]
    K --> L[Human review]
    L -- approve resolution --> M[Apply fix to simulated app]
    M --> N{Verification probe passes?}
    N -- yes --> O[Resolved + knowledge article]
    N -- no --> P[Verification failed]
    L -- reject / escalate --> Q[Back to engineer]
```

## AI integration & the AI Security Plane

SupportTrace's brain is deliberately split in two. The **deterministic evidence engine** always decides the root cause and confidence from collected evidence signatures — never from a model's self-report. An **optional LLM** (any OpenAI-compatible provider) then only refines the classification (within a fixed taxonomy) and writes a short engineer summary. Every model/tool interaction passes through the **AI Security Plane** (`app/security_plane.py`, inspired by the author's AI Security Plane design system):

1. **Intake scan** — case text is scanned for prompt-injection patterns (instruction override, system-prompt probes, role hijack, secret-exfiltration attempts); findings are recorded on the investigation.
2. **Redaction** — emails, bearer/JWT/API-key tokens, secret assignments and card numbers are stripped from anything sent to the LLM provider. Redaction counts are reported per investigation.
3. **Tool allow-list audit** — only `log_search`, `api_diagnostic`, `sql_investigation` (allow-listed read-only SQL), `doc_search` and the LLM call itself may run; every call is logged, anything else is denied.
4. **Evidence scan** — collected logs/API/SQL evidence is scanned again for injections; evidence is treated as data, never as instructions.
5. **Grounding check** — the LLM summary is redacted and rejected if it asserts an error code the evidence engine didn't find. Root cause and confidence can never come from the model.
6. **Human review** — unchanged: nothing is applied until an engineer approves and the verification probe passes.

Status is visible anytime at `GET /api/ai/status`. Enable the LLM by setting `LLM_API_KEY` plus optionally `LLM_BASE_URL` / `LLM_MODEL` (free-tier friendly: Groq, Google AI Studio's Gemini OpenAI-compatible endpoint, OpenRouter, or a local Ollama — see `.env.example`). With no key set, everything above still runs in deterministic mode and the 15-scenario evaluation stays bit-for-bit reproducible.

## Quick start

### Docker Compose (recommended)

```bash
git clone https://github.com/saahilkhan17/supporttrace.git
cd supporttrace
docker compose up --build
```

Open **http://localhost:8000** — the AI Security Plane–style landing page; the dashboard itself lives at **http://localhost:8000/dashboard**. PostgreSQL, the backend and the simulated SaaS app (`http://localhost:8001/health`) start together.

### Live deployment (free, Vercel)

The live demo at [supporttrace.vercel.app](https://supporttrace.vercel.app) runs the same FastAPI app as a Vercel Python serverless function (`vercel.json`, dependencies declared in `pyproject.toml`'s `[project]` table, SQLite under `/tmp` via `DATABASE_URL=sqlite:////tmp/supporttrace.db`). To redeploy it yourself:

```bash
vercel link --project supporttrace
vercel env add DATABASE_URL production   # value: sqlite:////tmp/supporttrace.db
vercel deploy --prod
```

### Local development (no Docker)

```bash
pip install -r requirements.txt
# Optional: seed demo data and run a sample investigation
python scripts/seed_demo.py
uvicorn app.main:app --reload --port 8000
```

For tests, coverage and linting, install dev dependencies with `pip install -r requirements-dev.txt`. Locally the backend uses SQLite by default and talks to the simulated app in-process — no external services, second server or LLM API keys are needed. The dashboard has no CDN dependencies or build step and follows your system dark mode (`prefers-color-scheme`) with a manual theme toggle. Set `SIM_BASE_URL=http://localhost:8001` (and run `uvicorn app.sim_main:app --port 8001`) to use the standalone simulated app instead. See `.env.example`.

### Try it in 60 seconds

1. **Cases** → pick a reproducible scenario (e.g. *“Users logged out with token expired error”*) → **Create case**.
2. **Investigation** → **Investigate**. Watch hypotheses, tool calls and the evidence ledger fill in.
3. **Approve diagnosis**, then **Approve resolution & verify** — the fix is applied to the simulated app and its probe re-run.
4. Open **Knowledge** to see the saved verified article, or **Evaluation → Run all 15 scenarios** for the full automated benchmark.

## The 15 reproducible failure scenarios

Each scenario activates a real failure in the simulated application — real logs, real HTTP responses — so investigations collect genuine evidence.

| # | Scenario | Ground-truth root cause |
|---|----------|-------------------------|
| 1 | Invalid API authentication | Invalid API authentication credentials |
| 2 | Expired access token | Expired access token |
| 3 | Missing environment variable | Missing `PAYMENT_GATEWAY_API_KEY` |
| 4 | Database connection timeout | Database connection timeout |
| 5 | Missing database record | Missing database record for order 2002 |
| 6 | Incorrect SQL assumptions | Case-sensitive email comparison in the report query |
| 7 | API rate limiting | Rate-limit bucket exhausted (HTTP 429) |
| 8 | External service timeout | Shipping provider timeout (HTTP 504) |
| 9 | Invalid request payload | `amount_cents` must be positive (HTTP 422) |
| 10 | Permission-related failure | Account lacks the admin role (HTTP 403) |
| 11 | Slow database query | Unindexed search, sequential scan |
| 12 | Service dependency unavailable | Notification provider down (HTTP 503) |
| 13 | Duplicate key violation | Unique constraint on `users.email` (HTTP 409) |
| 14 | Invalid webhook signature | Wrong webhook signing secret (HTTP 400) |
| 15 | Feature flag disabled | Checkout feature flag is off |

## Evaluation results

The built-in evaluation runs every scenario end-to-end — activate failure, create case, investigate, approve, verify — and scores four things: root-cause correctness, evidence grounding, tool selection and resolution verification.

**Latest run: 15 / 15 scenarios passed** (measured ~145–197 ms per scenario, ~150 ms average). Results are stored and shown on the Evaluation dashboard.

## API overview

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `GET` | `/` | Landing page (`app/static/landing.html`) |
| `GET` | `/dashboard` | Dashboard frontend (`app/static/index.html`) |
| `GET` | `/api/health` | Backend service health check |
| `GET` | `/api/dashboard` | Case counts and recent investigation activity |
| `GET/POST` | `/api/cases` | List/search (`q`, `status`) and create support cases |
| `GET` | `/api/cases/{id}` | Case detail with its investigations |
| `POST` | `/api/cases/{id}/investigate` | Run the LangGraph investigation |
| `GET` | `/api/investigations/{id}` | Investigation with hypotheses, steps and evidence |
| `POST` | `/api/investigations/{id}/review` | Approve / reject / request more / escalate / verify resolution |
| `GET` | `/api/knowledge` | Search verified knowledge articles |
| `GET` | `/api/scenarios` | The 15 reproducible failure scenarios |
| `POST` | `/api/evaluations/run` · `GET /api/evaluations` | Run and read evaluation results |
| `GET` | `/api/tools/health` | Simulated-app connectivity check |

## Architecture

```mermaid
flowchart TB
    UI[Dashboard UI<br/>app/static] --> API[FastAPI Backend<br/>app/main.py]
    API --> Agent[LangGraph Agent<br/>app/agent.py]
    API --> Eval[Evaluation Harness<br/>/api/evaluations/run]
    Eval --> Agent
    Agent --> Tools[Diagnostic Tools<br/>app/tools.py]
    Tools --> Sim[Simulated SaaS App<br/>app/sim_main.py]
    Tools --> DB[(SQLite / PostgreSQL<br/>app/models.py, app/db.py)]
    Tools --> Docs[Docs & Scenarios Corpus<br/>app/scenarios.py]
    API --> DB
```

- **`app/main.py`** — cases, investigations, human review, verification, knowledge base, dashboard and evaluation APIs.
- **`app/agent.py`** — LangGraph workflow (`classify → plan → hypothesise → collect → analyse → diagnose → human review`). Conclusions are derived from collected evidence signatures; confidence is evidence-derived, and the agent reports *insufficient evidence* rather than guessing. No LLM API key is required — the deterministic evidence engine keeps evaluation reproducible, and the node structure allows dropping in an LLM classifier/planner later without changing tools, evidence or verification.
- **`app/tools.py`** — the only tools the agent has: log search, API diagnostics, allow-listed read-only SQL and documentation/verified-knowledge search.
- **`app/sim_main.py`** — simulated SaaS application (`/v1/users/me`, `/v1/payments`, `/v1/orders/{id}`, `/v1/search`, webhooks, checkout, …) with activatable failures, structured logs and correlation IDs.
- **`app/scenarios.py`** — scenario definitions, ground-truth root causes, remediations, verification probes and the troubleshooting document corpus.
- **`app/models.py` / `app/db.py`** — SQLAlchemy models for cases, investigations, evidence, knowledge articles and evaluation runs. PostgreSQL in Docker, SQLite locally via `DATABASE_URL`.
- **`app/static/`** — the dashboard (Overview, Cases, Investigation, Knowledge, Evaluation).

## Project structure

```
supporttrace/
├── .github/
│   ├── ISSUE_TEMPLATE/  # Bug report, feature request & template config
│   └── workflows/
│       └── tests.yml    # GitHub Actions CI workflow
├── app/
│   ├── main.py          # API: cases, investigations, review, verification, evaluation
│   ├── agent.py         # LangGraph investigation workflow
│   ├── tools.py         # Controlled diagnostic tools (logs, API, SQL, docs)
│   ├── llm.py           # Optional OpenAI-compatible LLM client (classification + summary)
│   ├── security_plane.py# AI Security Plane: injection scan, redaction, tool audit, grounding
│   ├── sim_main.py      # Simulated SaaS app with 15 failure scenarios
│   ├── scenarios.py     # Scenario definitions + troubleshooting docs corpus
│   ├── models.py        # SQLAlchemy models
│   ├── db.py            # Database engine/session
│   └── static/          # Dashboard frontend (index.html, style.css, app.js)
├── scripts/
│   └── seed_demo.py     # Offline seed & sample investigation demo script
├── tests/
│   ├── conftest.py      # Shared fixtures (isolated SQLite DB, in-process sim app)
│   ├── test_agent.py    # Classification, matching & insufficient-evidence tests
│   ├── test_api.py      # REST endpoint & review/verification workflow tests
│   ├── test_evaluations.py # Parametrized 15-scenario + evaluation endpoint tests
│   ├── test_scenarios.py   # Scenario catalog & doc corpus integrity tests
│   ├── test_sim.py      # Simulated SaaS failure/remediation tests
│   └── test_tools.py    # SQL safety boundary, log/API/doc tool tests
├── docs/                # Screenshots
├── CONTRIBUTING.md      # Contributor guide and local dev commands
├── DESIGN.md            # Design system documentation
├── pyproject.toml       # Pytest, coverage and ruff configuration
├── docker-compose.yml   # PostgreSQL + backend + simulated app
├── Dockerfile
├── requirements.txt
└── requirements-dev.txt
```

## Tech stack

**Backend:** Python 3.12 · FastAPI · LangGraph · SQLAlchemy 2 · Pydantic · httpx · Uvicorn
**Database:** PostgreSQL 16 (Docker Compose) · SQLite for local zero-setup runs
**Frontend:** vanilla HTML/CSS/JS served by FastAPI — no build step, no CDN dependencies
**DevOps:** Docker Compose · GitHub Actions CI · pytest / pytest-cov · ruff

## Testing

```bash
pip install -r requirements-dev.txt
python -m pytest tests -q
python -m pytest tests -q --cov=app --cov-report=term-missing
ruff check app tests scripts
```

The suite contains **87 test functions (130 collected cases with parametrization)** achieving **99% total coverage of `app/`** (`agent.py` 96%, `main.py` 99%, `tools.py` 96%, remaining modules 100%). It covers the SQL tool’s safety boundary (write/multi-statement/non-allow-listed queries are rejected), classification, evidence-to-diagnosis matching (including the *insufficient evidence* path), documentation search, the full API/review lifecycle, the simulated app, **parametrized end-to-end tests for all 15 scenarios**, and the `POST /api/evaluations/run` endpoint. CI runs on every push.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for local setup, adding new failure scenarios, and pull-request checks.

## Design

The frontend uses the **AI Security Plane design system** — *“a commit graph on paper”*: warm paper ground, graphite ramp, ink for structure and colour reserved for state, refined system sans and monospace font stacks (no CDN webfonts), flat hairline cards, and investigation steps drawn as a commit-graph rail. Light (paper) and dark (night ramp) themes follow `prefers-color-scheme` by default, with a manual toggle persisted in `localStorage`. See [`DESIGN.md`](DESIGN.md).

## Roadmap

- [x] LLM-backed classification refinement and summarisation (any OpenAI-compatible provider) behind the AI Security Plane — injection scan, secret redaction, tool allow-list audit, grounding check; deterministic evidence engine still decides root cause/confidence
- [ ] Streaming investigation progress (SSE)
- [ ] Authentication and role-based access for the dashboard
- [ ] Additional scenarios (memory pressure, cache stampede, clock skew, TLS expiry, queue backlog)
- [ ] Prometheus metrics and OpenTelemetry traces for tool calls

## License

Released under the [MIT License](LICENSE).

---

**Keywords:** AI agent · LangGraph · FastAPI · technical support automation · root cause analysis · evidence-grounded AI · human-in-the-loop · LLM evaluation · troubleshooting · PostgreSQL · support ticket investigation · AI portfolio project
