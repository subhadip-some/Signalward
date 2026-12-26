# Signalward

Signalward is a web page and topic change monitoring dashboard built with **FastAPI**, **SQLite (WAL mode)**, **APScheduler**, and **Tavily** search and extraction APIs. It includes a built-in **Mock Mode** so you can run, test, and simulate change detection locally without an API key.

## Features

- **URL & Topic Monitors**: Track exact page URLs or discover top pages for a topic via Tavily Search.
- **Noise-Reduced Snapshots**: Normalizes fetched Markdown (stripping volatile timestamps, cookie/newsletter boilerplate, and extra blank lines) and hashes snapshots with SHA-256.
- **Unified Diff & Severity Triage**: Detects content changes, generates unified diffs, and filters alerts using Tier-2 keyword relevance scoring.
- **Dashboard & Alert Feed**: Web UI to create, pause/resume, delete, check, and simulate monitors, inspect color-coded diffs, and track unread alerts.
- **Background Scheduler & Webhooks**: Periodically scans due active monitors based on `interval_seconds` and optionally dispatches alerts to a Discord/Slack webhook.

## Project Structure

```text
signalward/
├── app.py                   # FastAPI app, lifespan, static mount, scheduler setup
├── config.py                # Environment & settings loader
├── requirements.txt         # Python dependencies
├── .env.example             # Example environment configuration
├── database/
│   ├── connection.py        # SQLite connection (WAL mode) & schema initialization
│   ├── models.py            # Pydantic request/response schemas
│   └── repositories.py      # Monitor, Snapshot, Alert, and Telemetry repositories
├── routes/
│   ├── dashboard_routes.py  # Dashboard HTML, /api/health, /api/stats
│   ├── monitor_routes.py    # Monitor CRUD, /api/check, /api/simulate
│   └── alert_routes.py      # /api/alerts, diff retrieval, read status
├── scheduler/
│   ├── scheduler.py         # APScheduler AsyncIOScheduler wrapper
│   └── monitoring_jobs.py   # Due-monitor scanning job
├── services/
│   ├── pipeline_service.py  # End-to-end resolve -> fetch -> detect -> alert pipeline
│   ├── discovery_service.py # URL canonicalization & topic resolution
│   ├── content_service.py   # Markdown fetching, normalization, and hashing
│   ├── change_detector.py   # Unified diff & similarity comparison
│   ├── relevance_service.py # Tier-2 keyword filter & Tier-3 research triage
│   ├── notification_service.py # Alert persistence & webhook dispatch
│   └── tavily_client.py     # Tavily Search, Extract, and research-style responses
├── static/                  # CSS, JS modules, and SVG logo
├── templates/
│   └── index.html           # Dashboard UI
├── utils/                   # Diffing, hashing, normalization, and URL helpers
└── tests/                   # Pytest unit and end-to-end API tests
```

## Quick Start

### 1. Create and activate a virtual environment (recommended)

```bash
python -m venv .venv
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

| Variable | Default | Description |
| --- | --- | --- |
| `TAVILY_API_KEY` | *(empty)* | Tavily API key (required when `MOCK_MODE=false`) |
| `MOCK_MODE` | `true` | When `true` (or when no valid API key is set), returns deterministic mock data without network calls |
| `DB_PATH` | `signalward.db` | Path to the SQLite database file |
| `PORT` | `8000` | Server port |
| `WEBHOOK_URL` | *(empty)* | Optional Slack/Discord webhook URL for alert notifications |

### 4. Run the server

```bash
uvicorn app:app --reload
```

Open `http://127.0.0.1:8000` in your browser.

## API Endpoints

- `GET /` — Web dashboard
- `GET /api/health` — Service health & mock mode status
- `GET /api/stats` — Monitor and alert counts
- `GET /api/monitors`, `POST /api/monitors` — List or create monitors
- `GET /api/monitors/{id}`, `PATCH /api/monitors/{id}`, `DELETE /api/monitors/{id}` — Inspect, update, or delete a monitor
- `POST /api/check` — Run a check on a monitor (`{"monitor_id": 1}`) or ad-hoc target
- `POST /api/simulate` — Run a change simulation (`{"monitor_id": 1}` or `{"target": "https://example.com"}`)
- `GET /api/alerts` — List alerts (`?unread_only=true` optional)
- `GET /api/alerts/{id}/diff` — Fetch an alert's unified diff
- `PATCH /api/alerts/{id}/read` — Mark an alert read/unread

## Running Tests

```bash
pytest -v
```
