"""
test_signals.py — Unit tests for SignalCreate schema and queue backpressure.
Covers schema validation, queue enqueue behaviour, and graceful overflow handling.
"""

import asyncio
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from app.schemas.signal import SignalCreate
from app.services import ingestion_queue as iq


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VALID_SIGNAL = {
    "component_id": "CACHE_CLUSTER_01",
    "component_type": "CACHE",
    "error_message": "Connection pool exhausted — all slots in use",
    "severity": "P1",
    "metadata": {"host": "redis-01.internal"},
    "timestamp": datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc),
}


def _fresh_queue(maxsize: int = 50_000) -> asyncio.Queue:
    """Return a brand-new asyncio.Queue for isolated test use."""
    return asyncio.Queue(maxsize=maxsize)


# ---------------------------------------------------------------------------
# TEST 1 — Valid SignalCreate with all fields passes
# ---------------------------------------------------------------------------

def test_valid_signal_passes() -> None:
    """A fully correct signal payload must deserialise without ValidationError."""
    signal = SignalCreate(**VALID_SIGNAL)
    assert signal.component_id == "CACHE_CLUSTER_01"
    assert signal.severity == "P1"
    assert signal.component_type == "CACHE"


# ---------------------------------------------------------------------------
# TEST 2 — SignalCreate without component_id raises ValidationError
# ---------------------------------------------------------------------------

def test_missing_component_id_raises() -> None:
    """Omitting component_id must raise a ValidationError."""
    bad = {k: v for k, v in VALID_SIGNAL.items() if k != "component_id"}
    with pytest.raises(ValidationError) as exc_info:
        SignalCreate(**bad)
    fields = [e["loc"][0] for e in exc_info.value.errors()]
    assert "component_id" in fields


# ---------------------------------------------------------------------------
# TEST 3 — SignalCreate with severity "P5" raises ValidationError
# ---------------------------------------------------------------------------

def test_invalid_severity_raises() -> None:
    """Severity 'P5' is not in the Literal set and must raise ValidationError."""
    bad = {**VALID_SIGNAL, "severity": "P5"}
    with pytest.raises(ValidationError) as exc_info:
        SignalCreate(**bad)
    fields = [e["loc"][0] for e in exc_info.value.errors()]
    assert "severity" in fields


# ---------------------------------------------------------------------------
# TEST 4 — enqueue_signal() puts item in queue
# ---------------------------------------------------------------------------

def test_enqueue_signal_puts_item_in_queue() -> None:
    """
    enqueue_signal() should increment signals_received and place the item
    on the global queue. We temporarily replace the module queue with a
    small test queue to avoid polluting the real one.
    """
    test_q: asyncio.Queue = _fresh_queue(maxsize=10)
    original_q = iq.signal_queue
    original_received = iq.signals_received

    try:
        # Monkeypatch the module-level queue
        iq.signal_queue = test_q
        iq.signals_received = 0
        iq.signals_received_window = 0

        signal_dict = SignalCreate(**VALID_SIGNAL).model_dump(mode="json")
        iq.enqueue_signal(signal_dict)

        assert test_q.qsize() == 1
        assert iq.signals_received == 1
    finally:
        # Restore originals
        iq.signal_queue = original_q
        iq.signals_received = original_received


# ---------------------------------------------------------------------------
# TEST 5 — Queue overflow drops signal gracefully (backpressure test)
# ---------------------------------------------------------------------------

def test_queue_overflow_drops_signal_gracefully() -> None:
    """
    Filling the queue to maxsize then calling enqueue_signal() must NOT raise
    an exception — the signal is silently dropped with a warning log.
    """
    maxsize = 5
    test_q: asyncio.Queue = _fresh_queue(maxsize=maxsize)
    original_q = iq.signal_queue
    original_received = iq.signals_received

    try:
        iq.signal_queue = test_q
        iq.signals_received = 0
        iq.signals_received_window = 0

        signal_dict = SignalCreate(**VALID_SIGNAL).model_dump(mode="json")

        # Fill queue to capacity
        for _ in range(maxsize):
            iq.enqueue_signal(signal_dict)

        assert test_q.qsize() == maxsize
        accepted_before = iq.signals_received

        # One more enqueue — queue is full, signal must be DROPPED without exception
        iq.enqueue_signal(signal_dict)  # Must not raise

        # signals_received should NOT increment on a dropped signal
        assert iq.signals_received == accepted_before
        assert test_q.qsize() == maxsize  # Queue size unchanged

    finally:
        iq.signal_queue = original_q
        iq.signals_received = original_received
