# Smart Restock — Inventory Alert System

A demand-aware inventory console: a FastAPI backend runs a live simulation of sales/receipts/adjustments, continuously recomputes each product's reorder point from actual usage, raises and auto-resolves alerts, detects anomalous sales days, and auto-queues restock orders — all surfaced through a React console with an AI assistant you can ask plain-language questions.

## Contents

- [What it does](#what-it-does)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [How the numbers are calculated](#how-the-numbers-are-calculated)
- [API overview](#api-overview)
- [Testing](#testing)
- [Deployment](#deployment)

## What it does

**Console pages** (`frontend/src/pages`):

| Page | Route | Purpose |
|---|---|---|
| Dashboard | `/` | KPI cards, stock table sorted by urgency, category breakdown, live alert feed |
| Products | `/products` | Catalog grouped by category, stock-level bars, anomaly badges |
| Suppliers | `/suppliers` | Lead time and product count per supplier |
| Recommendations | `/recommendations` | What to order right now, how much, and why — sorted by urgency |
| Alerts | `/alerts` | Filterable by severity/status, one alert per product, auto-resolves |
| Anomalies | `/anomalies` | Statistically unusual sales days (z-score based), with AI-generated explanations |
| Restocks | `/restocks` | In-flight orders, live progress and countdown to arrival |
| Simulation | `/simulation` | Ticker status, manual "trigger tick," full transaction log |

**AI features** (Groq): a floating assistant popover on every page turns a plain-language question ("which items will run out this week?") into a structured filter + summary; the Anomalies page gets a 1–2 sentence AI explanation and recommended action per detected anomaly. Both fall back to a deterministic, non-AI result if the LLM call fails — the console never breaks because of it.

**Background engine**: a ticker fires every `SIMULATION_INTERVAL_SECONDS`, generating a sale or inventory adjustment for a randomly chosen product (capped per-product per day to stay realistic), evaluates alerts, and auto-queues a restock order once a product crosses its demand-aware reorder point — arriving after a compressed version of its real lead time so restocks are visible within a session instead of days later.

## Tech stack

- **Backend**: FastAPI, SQLAlchemy 2.x, SQLite (or Postgres — see [Deployment](#deployment)), APScheduler, Groq
- **Frontend**: React 19, Vite, Tailwind CSS v4, React Router, Recharts, Axios, lucide-react

## Project structure

```
backend/
  app/
    models/        SQLAlchemy models (Product, Supplier, Transaction, Alert, PendingRestock)
    schemas/        Pydantic request/response schemas
    routers/        FastAPI route handlers, one file per resource
    services/       Business logic — demand, alerts, anomaly detection, simulation, query agent
    seed.py         Synthetic catalog + historical transaction generator
    main.py         App wiring, CORS, scheduler lifecycle, auto-seed-on-empty-db
  tests/            pytest suite (73 tests)
frontend/
  src/
    pages/          One component per route
    components/     Shared UI (Sidebar, AiAssistant, badges, states, cards)
    api/client.js    Axios client covering every backend endpoint
    lib/             Formatting, category/status color maps
    hooks/           useApi (fetch + polling), useSort
render.yaml         Render Blueprint (backend web service + Postgres + frontend static site)
```

## Getting started

### Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # if present — otherwise see Configuration below
uvicorn app.main:app --reload --port 8000
```

The database auto-seeds on first startup if it's empty (fresh SQLite file or a brand-new Postgres instance), so there's no separate seed step required. To reseed deliberately:

```bash
python -m app.seed --fresh
```

API docs: `http://localhost:8000/docs`. Health check: `http://localhost:8000/health`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Opens at `http://localhost:5173` and talks to the backend at `http://localhost:8000` by default (see `VITE_API_BASE_URL` below to point it elsewhere).

## Configuration

Backend reads from `backend/.env` (see `app/config.py` for the full list and defaults):

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./inventory.db` | Any SQLAlchemy URL; Postgres also supported |
| `CORS_ORIGINS` | `["http://localhost:5173", "http://localhost:3000"]` | Must include your frontend's actual origin |
| `GROQ_API_KEY` | — | Required for the AI assistant and anomaly explanations; get one at [console.groq.com](https://console.groq.com) |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Fast, JSON-mode-capable — see [current Groq models](https://console.groq.com/docs/models) if this ever 404s |
| `DEMAND_LOOKBACK_DAYS` | `30` | Window for average daily usage and anomaly baseline |
| `ALERT_COOLDOWN_HOURS` | `4` | Minimum gap before a resolved alert can re-fire |
| `SIMULATION_ENABLED` | `true` | Turn off the background ticker entirely |
| `SIMULATION_INTERVAL_SECONDS` | `15` | Time between ticker events |
| `SIMULATION_TIME_SCALE_SECONDS` | `90` | Real seconds standing in for 1 simulated day (restock arrival only — never affects displayed lead times) |

Frontend reads one build-time variable (`frontend/.env`, see `.env.example`):

| Variable | Default | Notes |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:8000` | Baked in at build time — rebuild after changing it |

`GROQ_API_KEY` is a secret: never commit it. It's already excluded via `.gitignore`.

## How the numbers are calculated

- **Average daily usage** — winsorized mean of daily sales over the lookback window (isolated spike days get clipped before averaging), further capped so it can never push the dynamic reorder point past 4× a product's static threshold. Both protections exist because a plain mean lets one bad day (or a burst of simulated activity) permanently distort every downstream number.
- **Dynamic reorder point** — `avg_daily_usage × lead_time_days + safety_stock`.
- **Suggested reorder quantity** — enough to reach `target_coverage_days` of stock at the current usage rate.
- **Needs reorder** — stock at or below *either* the static threshold or the dynamic reorder point.
- **Alert severity** — `STOCKOUT/CRITICAL` at zero stock; otherwise `LOW_STOCK`, tiered `CRITICAL`/`WARNING`/`INFO` by days-until-stockout and threshold proximity. Resolves once stock clears the static threshold; a product holds at most one active alert, refreshed in place rather than duplicated.
- **Anomaly detection** — z-score over the trailing window (today excluded, since a still-accumulating partial day would skew the baseline): `spike` when `z > 2`, `drop_to_zero` when quantity is 0 and `z < -2`.
- **Restock trigger** — queues when stock crosses the dynamic reorder point (falling back to the static threshold only when there's no sales history yet to compute one), sized off the same suggested-quantity formula, arriving after a compressed version of the real lead time.

## API overview

All routes are under the FastAPI app; full interactive docs at `/docs`.

| Resource | Routes |
|---|---|
| Products | `GET/POST /products`, `GET/PATCH /products/{id}`, `GET /products/{id}/reorder`, `GET /products/{id}/anomalies`, `GET /products/anomalies/all`, `GET /products/reorder-recommendations` |
| Transactions | `GET/POST /transactions`, `GET /transactions/{id}` |
| Alerts | `GET /alerts` |
| Suppliers | `GET /suppliers`, `GET /suppliers/{id}` |
| Restocks | `GET /restocks` |
| Simulation | `GET /simulation/status`, `POST /simulation/tick` |
| AI query | `POST /query` |
| Health | `GET /health` |

## Testing

```bash
cd backend
pytest
```

73 tests covering reorder math, alert lifecycle (trigger/resolve/dedup), anomaly detection (including winsorization and the demand ceiling), the restock cycle, and the query agent — all Groq calls are mocked in tests, so the suite never makes a real API call.

## Deployment

`render.yaml` at the repo root defines a full [Render Blueprint](https://render.com/docs/blueprint-spec): a Python web service for the backend, a free Postgres database, and a static site for the frontend. In Render: **New → Blueprint**, point it at this repo; you'll be prompted once for `GROQ_API_KEY`.

Notes:
- The database auto-seeds on first boot, so a fresh Postgres instance or an ephemeral SQLite disk both come up with a populated catalog.
- Render's free tier spins services down after 15 minutes idle — the background ticker pauses while asleep and the first request after a nap will be slow.
- `frontend/src/api/client.js` reads `VITE_API_BASE_URL` at build time; if you change it, redeploy the frontend rather than just restarting it.
