"""
mock_failure.py — Cascading Failure Simulator for the IMS backend.

Simulates a realistic multi-component failure scenario by sending signals
to POST /signals. Demonstrates the debouncing, alerting, and work-item
creation pipeline end-to-end.

Scenario:
  Phase 1 — RDBMS Master outage (P0, 50 signals)
  Phase 2 — Cache cascade failure (P1, 30 signals)
  Phase 3 — API gateway degradation (P2, 20 signals)
  Phase 4 — Message queue backlog (P2, 15 signals)

Usage:
  python sample_data/mock_failure.py
  python sample_data/mock_failure.py --url http://your-host:8000
"""

import argparse
import random
import sys
import time
from datetime import datetime, timezone, timedelta

try:
    import httpx
except ImportError:
    print("ERROR: httpx is required. Install it with: pip install httpx")
    sys.exit(1)


# ──────────────────────────────────────────────────────────────────────────────
# Failure scenario definitions
# ──────────────────────────────────────────────────────────────────────────────

FAILURE_PHASES = [
    {
        "name": "Phase 1 - RDBMS Master Outage",
        "component_id": "DB_MASTER_01",
        "component_type": "RDBMS",
        "severity": "P0",
        "count": 50,
        "delay_range": (0.01, 0.05),
        "error_messages": [
            "Connection refused: PostgreSQL primary at 10.0.1.10:5432",
            "FATAL: too many connections for role 'app_service'",
            "ERROR: could not open relation — disk I/O error on pg_data volume",
            "Connection timeout after 30s: pg-master.internal:5432",
            "FATAL: WAL sender process crashed — replication lag critical",
            "ERROR: canceling statement due to lock timeout — deadlock detected",
            "PANIC: could not write to file pg_xlog — no space left on device",
            "ERROR: prepared transaction limit reached — cannot start new tx",
        ],
        "metadata_template": {
            "host": "pg-master.internal",
            "port": 5432,
            "database": "production",
            "replication_lag_ms": None,  # filled randomly
        },
    },
    {
        "name": "Phase 2 - Cache Cascade Failure",
        "component_id": "CACHE_CLUSTER_01",
        "component_type": "CACHE",
        "severity": "P1",
        "count": 30,
        "delay_range": (0.02, 0.08),
        "error_messages": [
            "Connection pool exhausted — all 512 slots in use",
            "CLUSTERDOWN: the cluster is down — hash slot migration in progress",
            "ERR max number of clients reached on redis-node-03",
            "Timeout reading from Redis replica at 10.0.2.15:6379",
            "READONLY: cannot write to a read-only replica — failover incomplete",
            "OOM command not allowed when used memory > maxmemory",
        ],
        "metadata_template": {
            "host": "redis-cluster.internal",
            "port": 6379,
            "connected_clients": None,
        },
    },
    {
        "name": "Phase 3 - API Gateway Degradation",
        "component_id": "API_GATEWAY_01",
        "component_type": "API",
        "severity": "P2",
        "count": 20,
        "delay_range": (0.03, 0.10),
        "error_messages": [
            "504 Gateway Timeout: upstream /api/v2/users took 32.1s",
            "503 Service Unavailable: circuit breaker OPEN for payments-service",
            "429 Too Many Requests: rate limit exceeded for tenant acme-corp",
            "502 Bad Gateway: upstream connection reset by peer",
            "500 Internal Server Error: NullPointerException in OrderService.process()",
        ],
        "metadata_template": {
            "host": "api-gw.internal",
            "port": 443,
            "upstream_latency_ms": None,
            "status_code": None,
        },
    },
    {
        "name": "Phase 4 - Message Queue Backlog",
        "component_id": "MSG_QUEUE_01",
        "component_type": "QUEUE",
        "severity": "P2",
        "count": 15,
        "delay_range": (0.05, 0.15),
        "error_messages": [
            "Consumer lag exceeded 50,000 messages on topic events.payments",
            "Broker 3 unresponsive — partition leadership election in progress",
            "Producer delivery timeout: 120s exceeded for events.orders",
            "Message rejected: max queue depth reached (1,000,000)",
            "Consumer group rebalancing timed out — 3 consumers unresponsive",
        ],
        "metadata_template": {
            "host": "kafka-broker-01.internal",
            "port": 9092,
            "consumer_lag": None,
            "partition": None,
        },
    },
]


# ──────────────────────────────────────────────────────────────────────────────
# Signal sender
# ──────────────────────────────────────────────────────────────────────────────

def build_signal(phase: dict, index: int) -> dict:
    """Build a single signal payload with realistic variation."""
    meta = dict(phase["metadata_template"])

    # Fill in random metadata values
    if "replication_lag_ms" in meta:
        meta["replication_lag_ms"] = random.randint(500, 30000)
    if "connected_clients" in meta:
        meta["connected_clients"] = random.randint(400, 512)
    if "upstream_latency_ms" in meta:
        meta["upstream_latency_ms"] = random.randint(5000, 60000)
    if "status_code" in meta:
        meta["status_code"] = random.choice([500, 502, 503, 504])
    if "consumer_lag" in meta:
        meta["consumer_lag"] = random.randint(10000, 100000)
    if "partition" in meta:
        meta["partition"] = random.randint(0, 11)

    # Add slight timestamp jitter (signals arrive over a window)
    jitter = timedelta(milliseconds=random.randint(0, 2000))
    ts = datetime.now(timezone.utc) - timedelta(seconds=index * 0.1) + jitter

    return {
        "component_id": phase["component_id"],
        "component_type": phase["component_type"],
        "error_message": random.choice(phase["error_messages"]),
        "severity": phase["severity"],
        "metadata": meta,
        "timestamp": ts.isoformat(),
    }


def run_simulation(base_url: str) -> None:
    """Execute the full cascading failure simulation."""
    print("=" * 70)
    print("  IMS - Cascading Failure Simulator")
    print("=" * 70)
    print(f"  Target: {base_url}")
    print(f"  Time:   {datetime.now(timezone.utc).isoformat()}")
    print("=" * 70)
    print()

    total_sent = 0
    total_accepted = 0
    total_dropped = 0

    client = httpx.Client(base_url=base_url, timeout=10.0)

    # Quick health check
    try:
        health = client.get("/health")
        print(f"  Health check: {health.status_code}")
        if health.status_code != 200:
            print("  [WARN] Backend is not fully healthy. Proceeding anyway...\n")
        else:
            print("  [OK] Backend is healthy\n")
    except Exception as exc:
        print(f"  [FAIL] Cannot reach backend: {exc}")
        print(f"     Make sure the IMS backend is running at {base_url}")
        sys.exit(1)

    for phase in FAILURE_PHASES:
        print(f"--- {phase['name']} " + "-" * (41 - len(phase['name'])))
        print(f"    Component: {phase['component_id']} ({phase['component_type']})")
        print(f"    Severity:  {phase['severity']}")
        print(f"    Signals:   {phase['count']}")
        print()

        phase_accepted = 0
        phase_errors = 0

        for i in range(phase["count"]):
            signal = build_signal(phase, i)
            try:
                resp = client.post("/signals", json=signal)
                if resp.status_code == 202:
                    phase_accepted += 1
                    total_accepted += 1
                elif resp.status_code == 429:
                    total_dropped += 1
                    print(f"    [WARN] Rate limited (429) at signal {i+1}")
                else:
                    phase_errors += 1
                    print(f"    [ERR] Unexpected {resp.status_code} at signal {i+1}")
            except Exception as exc:
                phase_errors += 1
                print(f"    [ERR] Error sending signal {i+1}: {exc}")

            total_sent += 1

            # Random delay between signals
            delay = random.uniform(*phase["delay_range"])
            time.sleep(delay)

        print(f"    -> Sent: {phase['count']} | Accepted: {phase_accepted} | Errors: {phase_errors}")
        print()

        # Brief pause between phases (simulate cascading timing)
        if phase != FAILURE_PHASES[-1]:
            cascade_delay = random.uniform(0.5, 1.5)
            print(f"    [WAIT] Cascade propagation delay: {cascade_delay:.1f}s...\n")
            time.sleep(cascade_delay)

    # ── Summary ────────────────────────────────────────────────────────────
    print("=" * 70)
    print("  SIMULATION COMPLETE")
    print("=" * 70)
    print(f"  Total signals sent:     {total_sent}")
    print(f"  Total accepted (202):   {total_accepted}")
    print(f"  Total rate-limited:     {total_dropped}")
    print()
    print("  Expected Work Items Created:")
    print("    - DB_MASTER_01      (RDBMS, P0)  -- 1 work item, ~50 signals grouped")
    print("    - CACHE_CLUSTER_01  (CACHE, P1)  -- 1 work item, ~30 signals grouped")
    print("    - API_GATEWAY_01    (API,   P2)  -- 1 work item, ~20 signals grouped")
    print("    - MSG_QUEUE_01      (QUEUE, P2)  -- 1 work item, ~15 signals grouped")
    print()
    print(f"  Dashboard: {base_url.replace('localhost', '127.0.0.1')}")
    print(f"  Swagger:   {base_url}/docs")
    print("=" * 70)

    client.close()


# ──────────────────────────────────────────────────────────────────────────────
# CLI entry point
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="IMS Cascading Failure Simulator")
    parser.add_argument(
        "--url",
        default="http://localhost:8000",
        help="Base URL of the IMS backend (default: http://localhost:8000)",
    )
    args = parser.parse_args()
    run_simulation(args.url)
