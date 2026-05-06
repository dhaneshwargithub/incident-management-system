# Infrastructure & Architecture Planning

## 1. System Overview
The goal of the Incident Management System (IMS) is to ingest high-volume failure signals from various infrastructure components and provide a robust workflow for engineers to manage and resolve incidents.

Given the potential for high-volume cascading failures, the system must be highly resilient, asynchronous, and capable of handling burst traffic without dropping connections or crashing.

## 2. Three-Database Architecture

Instead of relying on a single monolithic database, we chose a purpose-built three-database architecture to separate concerns and maximize throughput.

### 2.1 PostgreSQL (Source of Truth)
- **Role**: Stores `WorkItem` states and `RCA` (Root Cause Analysis) records.
- **Rationale**: We need strict ACID transactional guarantees when advancing the state machine of an incident (e.g., from `INVESTIGATING` to `RESOLVED`). PostgreSQL ensures that state transitions and RCA linkages are perfectly consistent.

### 2.2 MongoDB (Data Lake)
- **Role**: Stores the raw, high-volume signal audit log.
- **Rationale**: When a cascade failure occurs, thousands of signals might be fired per second. MongoDB is schemaless and highly optimized for append-only write throughput. Storing raw signals here prevents our relational database (PostgreSQL) from being overwhelmed by write locks.

### 2.3 Redis (Hot-Path Cache)
- **Role**: Caches the active dashboard state and incident lists.
- **Rationale**: The React frontend polls for updates frequently. Querying PostgreSQL with complex joins on every refresh would degrade performance. Redis provides sub-millisecond reads, ensuring the dashboard remains ultra-responsive even under heavy load. The cache operates on a 30-second TTL to ensure eventual consistency.

## 3. Backpressure & Rate Limiting Strategy

To prevent Out-Of-Memory (OOM) errors during traffic spikes, we implemented a multi-layered backpressure strategy:

1. **API Rate Limiting**: The `POST /signals` endpoint is protected by `slowapi`, enforcing a hard limit of 1000 requests per minute per IP.
2. **In-Memory Queue**: Accepted signals are placed into an `asyncio.Queue` with a strict `maxsize=50_000`. This completely decouples HTTP ingestion from database write speeds.
3. **Graceful Dropping**: If the queue reaches its 50,000 capacity, new signals are caught via an `asyncio.QueueFull` exception and dropped silently with a warning log. This guarantees the API will never crash due to memory exhaustion.

## 4. Concurrency & Debouncing

When an infrastructure component fails (e.g., `DB_MASTER_01`), it may fire 50 signals simultaneously. We must group these into a single `WorkItem`.
- **Implementation**: A global `asyncio.Lock` is used during the debounce check. 
- **Flow**: The system checks PostgreSQL for an active `WorkItem` for the component within a 10-second sliding window. If none exists, a new `WorkItem` is created. If one exists, the signal count is incremented. The lock ensures atomic creation even under highly concurrent async execution.
