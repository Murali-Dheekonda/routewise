# RouteWise — Resilient LLM Gateway

RouteWise is a fault-tolerant LLM routing gateway built with **FastAPI**, **Redis**, and **SQLite**. It provides multi-provider failover, per-provider circuit breakers, atomic Redis token-bucket rate limiting, team-level daily cost caps, response caching, Prometheus metrics, and a live chaos-testing control room.

## Key Features
- **Multi-Provider Routing & Failover:** Routes requests across OpenAI, Anthropic, Ollama, and a deterministic Mock fallback using `priority`, `cheapest`, or `fastest` (EWMA latency-based) strategies.
- **Circuit Breakers:** Per-provider state machines (`closed` → `open` → `half-open`) fail fast when an upstream provider degrades and probe recovery automatically after cooldown.
- **Atomic Rate Limiting:** Lua-scripted Redis token bucket enforces per-team requests-per-minute limits without race conditions under concurrent load.
- **Cost Governance & Caching:** Tracks daily spend per API key in Redis (`402` enforcement when exhausted) and caches identical prompts via SHA-256 keys (`$0` cost on cache hits).
- **Observability & Chaos Testing:** Exposes `/metrics` for Prometheus, logs every request to SQLite, and includes a live dashboard to inject simulated provider outages (`Kill` / `Revive`).

## Architecture
- `main.py` — FastAPI gateway, authentication, routing engine, and Prometheus instrumentation
- `providers.py` — Unified async provider adapters (`OpenAI`, `Anthropic`, `Ollama`, `Mock`)
- `resilience.py` — Circuit breaker state machine and atomic Redis Lua token bucket
- `db.py` — SQLite request telemetry and aggregation queries
- `config.py` — Per-team API keys, RPM limits, and daily USD budgets
- `static/index.html` — Live monitoring dashboard and interactive playground

## Quick Start

### 1. Start Redis
```bash
docker compose up -d
```

### 2. Install Dependencies & Run Server
```bash
python -m venv .venv
.venv\Scripts\Activate.ps1   # Windows PowerShell
pip install -r requirements.txt
uvicorn main:app --reload
```

### 3. Open Dashboard & Run Load Test
- **Live Dashboard:** `http://localhost:8000`
- **Swagger API Docs:** `http://localhost:8000/docs`
- **Prometheus Metrics:** `http://localhost:8000/metrics`
- **Rate-Limit Test:** `python load_test.py`
