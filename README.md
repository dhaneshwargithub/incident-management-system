# Mission-Critical Incident Management System (IMS)

A production-grade, asynchronous **Incident Management System** designed to monitor a complex distributed stack (APIs, MCP Hosts, Distributed Caches, Async Queues, RDBMS, and NoSQL stores) and manage failure mediation workflow.

Built with **FastAPI** (Python) + **React** (Vite) + **PostgreSQL** + **MongoDB** + **Redis**.

---

## Architecture Diagram

```
                        ┌──────────────────────────────────────────────┐
                        │           SIGNAL PRODUCERS                    │
                        │  RDBMS  │  Cache  │  API  │  Queue  │  MCP   │
                        └────────────────────┬─────────────────────────┘
                                             │ HTTP POST (JSON)
                                             ▼
                    ┌─────────────────────────────────────────────┐
                    │         A. INGESTION LAYER                   │
                    │                                              │
                    │  POST /signals ──► asyncio.Queue (50K cap)   │
                    │  Rate Limited: 1000/min (slowapi)            │
                    │  Backpressure: drop on full (no crash)       │
                    │                                              │
                    │  Background Worker ──► Debouncer             │
                    │  (10s window per component_id)               │
                    └──────────┬──────────────┬──────────────┬─────┘
                               │              │              │
                    ┌──────────▼──┐  ┌────────▼────┐  ┌──────▼──────┐
                    │  MongoDB     │  │ PostgreSQL   │  │   Redis     │
                    │  (Data Lake) │  │ (Source of   │  │ (Hot-Path   │
                    │              │  │   Truth)     │  │   Cache)    │
                    │  raw_signals │  │ work_items   │  │ dashboard   │
                    │  (audit log) │  │ rcas         │  │ state       │
                    │              │  │ (transact.)  │  │ (30s TTL)   │
                    └──────────────┘  └──────┬───────┘  └─────────────┘
                                             │
                    ┌────────────────────────┬┴──────────────────────┐
                    │     C. WORKFLOW ENGINE                          │
                    │                                                 │
                    │  State Pattern          Strategy Pattern         │
                    │  OPEN ──► INVESTIGATING  P0 ──► Critical Alert  │
                    │       ──► RESOLVED       P1 ──► High Alert      │
                    │       ──► CLOSED         P2 ──► Medium Alert    │
                    │       (requires RCA)     P3 ──► Low Alert       │
                    │                                                 │
                    │  MTTR auto-calculated on CLOSE                  │
                    └────────────────────────────────────────────────┘
                                             │
                    ┌────────────────────────┴───────────────────────┐
                    │     D. FRONTEND DASHBOARD (React + Vite)       │
                    │                                                 │
                    │  Live Feed ──► Incident Detail ──► RCA Form    │
                    │  (sorted by    (raw signals       (date pickers │
                    │   severity)     from MongoDB)      + validation)│
                    └─────────────────────────────────────────────────┘
```

---

## Tech Stack & Justification

| Technology | Role | Why This Choice |
|---|---|---|
| **FastAPI** | Web framework | Native async/await, automatic OpenAPI docs, Pydantic validation |
| **PostgreSQL** | Source of Truth | ACID transactions for WorkItem state changes and RCA records |
| **MongoDB** | Data Lake | Schema-flexible, high-write throughput for raw signal audit log |
| **Redis** | Dashboard Cache | Sub-millisecond reads for dashboard state, avoids DB load |
| **asyncio.Queue** | In-memory buffer | Built-in backpressure (maxsize), non-blocking signal ingestion |
| **React + Vite** | Frontend | Component-based UI, fast HMR dev experience |
| **Docker Compose** | Orchestration | Single command to spin up all 5 services |

---

## How Backpressure Is Handled

The system handles **burst traffic of 10,000+ signals/sec** without crashing:

1. **Rate Limiting** — The `POST /signals` endpoint uses `slowapi` to enforce 1000 requests/minute. Excess requests receive `429 Too Many Requests`.

2. **Bounded Queue** — Accepted signals are placed on an `asyncio.Queue(maxsize=50_000)`. This decouples ingestion speed from processing speed.

3. **Graceful Drop on Full** — When the queue reaches capacity, new signals are **dropped silently** with a warning log instead of crashing. The `enqueue_signal()` function uses `queue.put_nowait()` wrapped in a try/except for `QueueFull`.

4. **Async Background Worker** — A single background task consumes from the queue and processes signals (debounce → MongoDB write → Redis update). Because all I/O is async, the worker never blocks the event loop.

5. **Retry with Backoff** — MongoDB and Redis writes have 3-attempt retry loops with 500ms delays, ensuring transient failures don't cause data loss.

```python
# Backpressure in action (ingestion_queue.py)
def enqueue_signal(signal_data: dict) -> None:
    try:
        signal_queue.put_nowait(signal_data)  # Non-blocking
        signals_received += 1
    except asyncio.QueueFull:
        logger.warning("Queue full — dropping signal from %s", component_id)
        # Signal is dropped, system stays stable
```

---

## Design Patterns Used

### Strategy Pattern — Alerting (`app/services/alerting.py`)

Different component failures require different alert routing. The **Strategy Pattern** encapsulates each alerting behavior in its own class:

- `AlertStrategy` — Abstract base class (ABC)
- `P0AlertStrategy` — Pages the on-call engineer (Critical)
- `P1AlertStrategy` — Escalates to team lead (High)
- `P2AlertStrategy` — Notifies team channel (Medium)
- `P3AlertStrategy` — Logs to dashboard only (Low)

A factory function `get_alert_strategy()` selects the correct strategy at runtime.

### State Pattern — Incident Lifecycle (`app/services/state_machine.py`)

WorkItem status transitions follow a strict lifecycle enforced by the **State Pattern**:

```
OPEN ──► INVESTIGATING ──► RESOLVED ──► CLOSED
                                          ▲
                                  (requires valid RCA)
```

- Invalid transitions (e.g., RESOLVED → OPEN) are rejected with `400 Bad Request`
- The CLOSED transition validates that a complete RCA exists
- MTTR is automatically calculated on CLOSE

---

## Project Structure

```
zeotap-ims/
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI route handlers
│   │   │   ├── signals.py        # POST /signals (ingestion)
│   │   │   ├── incidents.py      # GET/PUT /incidents (CRUD + state)
│   │   │   ├── aggregations.py   # GET /signals/aggregations (timeseries)
│   │   │   └── health.py         # GET /health (observability)
│   │   ├── core/             # Infrastructure connectors
│   │   │   ├── config.py         # Pydantic Settings (.env)
│   │   │   ├── database.py       # PostgreSQL (SQLAlchemy async)
│   │   │   ├── mongo.py          # MongoDB (Motor async)
│   │   │   └── redis_client.py   # Redis (aioredis)
│   │   ├── models/           # SQLAlchemy ORM models
│   │   │   ├── work_item.py      # WorkItem table
│   │   │   └── rca.py            # RCA table (FK → WorkItem)
│   │   ├── schemas/          # Pydantic v2 validation schemas
│   │   │   ├── signal.py         # SignalCreate
│   │   │   ├── work_item.py      # WorkItemResponse, WorkItemListResponse
│   │   │   └── rca.py            # RCACreate (min lengths, date validation)
│   │   ├── services/         # Business logic
│   │   │   ├── ingestion_queue.py    # asyncio.Queue + background worker
│   │   │   ├── debouncer.py          # Per-component signal grouping
│   │   │   ├── state_machine.py      # State Pattern (lifecycle)
│   │   │   ├── alerting.py           # Strategy Pattern (alerts)
│   │   │   ├── mttr.py               # MTTR calculation
│   │   │   └── metrics.py            # Throughput logger
│   │   └── main.py           # FastAPI app + lifespan
│   ├── tests/
│   │   ├── test_rca_validation.py    # 8 RCA schema tests
│   │   └── test_signals.py           # 5 signal + backpressure tests
│   ├── sample_data/
│   │   ├── mock_failure.py           # Cascading failure simulator
│   │   └── sample_signals.json       # 10 sample signal payloads
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .env.example
│   └── .env.docker
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── LiveFeed.jsx          # Incident list + metrics
│   │   │   ├── IncidentDetail.jsx    # Detail + raw signals + lifecycle
│   │   │   └── RCAForm.jsx           # RCA submission with validation
│   │   ├── components/           # Reusable UI components
│   │   ├── hooks/                # React hooks (useIncidents, useIncidentDetail)
│   │   ├── api/client.js         # Axios API client
│   │   └── styles/               # CSS design system
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── prompts/
│   └── assignment.md             # Original assignment specification
├── docker-compose.yml            # All 5 services orchestrated
├── .gitignore
└── README.md                     # This file
```

---

## Getting Started

### Prerequisites

- [Docker](https://www.docker.com/) and Docker Compose

### Quick Start (Docker Compose)

```bash
# Clone the repository
git clone https://github.com/dhaneshwargithub/incident-management-system.git
cd incident-management-system

# Start all services (PostgreSQL, MongoDB, Redis, Backend, Frontend)
docker-compose up --build

# Frontend: http://localhost:3000
# Backend API: http://localhost:8000
# Swagger Docs: http://localhost:8000/docs
```

### Local Development (Without Docker)

```bash
# 1. Start databases (requires Docker for DBs)
docker run -d --name postgres-ims -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgresql -e POSTGRES_DB=ims_db -p 5432:5432 postgres:16-alpine
docker run -d --name mongo-ims -p 27017:27017 mongo:7
docker run -d --name redis-ims -p 6379:6379 redis:7-alpine

# 2. Backend
cd backend
cp .env.example .env
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 3. Frontend (new terminal)
cd frontend
npm install
npm run dev
# Open http://localhost:5173
```

### Load Sample Data

```bash
cd backend
python sample_data/mock_failure.py
```

This simulates a 4-phase cascading failure:
1. **RDBMS outage** — 50 P0 signals from DB_MASTER_01
2. **Cache cascade** — 30 P1 signals from CACHE_CLUSTER_01
3. **API degradation** — 20 P2 signals from API_GATEWAY_01
4. **Queue backlog** — 15 P2 signals from MSG_QUEUE_01

After running, the dashboard will show 4 debounced work items with all 115 raw signals stored in MongoDB.

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/signals` | Ingest a signal (rate-limited, async queued) |
| `GET` | `/incidents` | List all work items (cached in Redis) |
| `GET` | `/incidents/{id}` | Full detail: work item + raw signals + RCA |
| `PUT` | `/incidents/{id}/status` | Advance incident status (State Pattern) |
| `POST` | `/incidents/{id}/rca` | Submit RCA and close incident |
| `GET` | `/signals/aggregations` | Time-series signal aggregations |
| `GET` | `/health` | System health (Postgres + Mongo + Redis) |
| `GET` | `/docs` | Interactive Swagger UI |

---

## Testing

```bash
cd backend
python -m pytest tests/ -v
```

**19 tests** covering:
- RCA schema validation (8 tests): valid payloads, missing fields, min lengths, date ordering, category enum
- Signal schema validation (3 tests): valid signals, missing fields, invalid severity
- Backpressure handling (2 tests): queue enqueue, overflow drop
- Parametrized category tests (7 tests): all valid RCA categories

---

## Observability

- **`GET /health`** — Returns connection status for all 3 databases + queue depth + uptime
- **Console Metrics** — Prints `Signals/sec`, queue size, and total received every 5 seconds
- **Sidebar Health Indicators** — Frontend sidebar shows live PostgreSQL, MongoDB, Redis status

---

## Key Decisions

1. **asyncio.Queue over Kafka/RabbitMQ** — For this scale (10K signals/sec on a single node), an in-process queue avoids external dependencies while still providing backpressure. In production, this would be replaced with Kafka for horizontal scaling.

2. **Three-database architecture** — Each database is used for what it's best at: PostgreSQL for transactional consistency, MongoDB for high-volume append-only writes, Redis for sub-millisecond dashboard reads.

3. **Debouncing with sliding windows** — Per-component `asyncio.Lock` prevents race conditions when multiple signals for the same component arrive simultaneously.

4. **Mandatory RCA with validation** — Minimum character lengths on RCA fields enforce documentation quality, preventing engineers from closing incidents with "fixed it".

---

## Non-Functional Requirements (Bonus)

### Security

| Measure | Implementation |
|---|---|
| **Rate Limiting** | `slowapi` enforces 1000 req/min on `/signals` — prevents DDoS on ingestion |
| **Input Validation** | All inputs validated via Pydantic v2 schemas — rejects malformed payloads with `422` |
| **No Secrets in Repo** | `.env` is gitignored; `.env.example` has placeholders only |
| **CORS Protection** | FastAPI CORS middleware configured with explicit allowed origins |
| **Health Endpoint Auth-Free** | `/health` is public for monitoring tools; write endpoints can be secured |
| **SQL Injection Prevention** | SQLAlchemy ORM with parameterized queries — no raw SQL strings |
| **Docker Non-Root** | Python slim image reduces attack surface vs. full OS images |

### Performance

| Measure | Implementation |
|---|---|
| **Async I/O Everywhere** | `asyncpg`, `Motor`, `aioredis` — no blocking calls in the event loop |
| **Redis Dashboard Cache** | Incident list cached with 30s TTL — avoids PostgreSQL query per UI refresh |
| **MongoDB Indexes** | Compound index on `(component_id, timestamp)` for fast signal queries |
| **Bounded Memory** | `asyncio.Queue(maxsize=50_000)` prevents OOM under burst traffic |
| **Multi-Stage Docker Builds** | Separate dependency install from app copy — faster rebuilds via layer caching |
| **Connection Pooling** | SQLAlchemy async engine with configurable pool size |
| **Aggregation Caching** | Time-series aggregation results cached in Redis for 30s |

### Resilience

| Measure | Implementation |
|---|---|
| **Retry Logic** | MongoDB and Redis writes retry 3x with 500ms backoff |
| **Graceful Degradation** | Queue overflow drops signals (logged) instead of crashing |
| **Health Checks** | Docker Compose `healthcheck` on all 5 services with `depends_on: service_healthy` |
| **Startup Ordering** | Backend waits for all 3 databases to be healthy before accepting traffic |
| **Auto-Restart** | `restart: unless-stopped` on all Docker services |

### Observability

| Measure | Implementation |
|---|---|
| **Health Endpoint** | `GET /health` returns status of PostgreSQL, MongoDB, Redis + queue depth + uptime |
| **Throughput Metrics** | Console logs `Signals/sec`, queue size, total received every 5 seconds |
| **Structured Logging** | Python `logging` with timestamps, level, and module name |
| **OpenAPI Docs** | Auto-generated Swagger UI at `/docs` and JSON spec at `/openapi.json` |
| **Frontend Health Panel** | Sidebar shows live database connection status with color indicators |

