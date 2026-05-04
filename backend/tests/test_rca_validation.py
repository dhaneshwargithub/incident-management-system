"""
test_rca_validation.py — Unit tests for RCACreate Pydantic v2 schema.
Tests cover valid payloads, field-length enforcement, date ordering, and category enum.
"""

from datetime import datetime, timezone, timedelta

import pytest
from pydantic import ValidationError

from app.schemas.rca import RCACreate


# ---------------------------------------------------------------------------
# Shared fixture — a fully valid RCA payload used as a baseline
# ---------------------------------------------------------------------------

VALID_BASE = {
    "root_cause_category": "CACHE",
    "root_cause_detail": "Redis connection pool was exhausted due to a connection leak in version 2.3.1 of the client library",
    "fix_applied": "Deployed hotfix v2.3.2 which closes idle connections properly",
    "prevention_steps": "Added connection pool monitoring alerts and circuit breaker",
    "incident_start": datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc),
    "incident_end": datetime(2024, 1, 15, 11, 30, 0, tzinfo=timezone.utc),
    "submitted_by": "jane.doe",
}


# ---------------------------------------------------------------------------
# TEST 1 — Valid RCA with all correct fields passes without error
# ---------------------------------------------------------------------------

def test_valid_rca_passes() -> None:
    """A fully correct RCA payload must deserialise without any ValidationError."""
    rca = RCACreate(**VALID_BASE)
    assert rca.root_cause_category == "CACHE"
    assert rca.submitted_by == "jane.doe"
    assert rca.incident_end > rca.incident_start


# ---------------------------------------------------------------------------
# TEST 2 — Missing root_cause_detail raises ValidationError
# ---------------------------------------------------------------------------

def test_missing_root_cause_detail_raises() -> None:
    """Omitting root_cause_detail must raise a ValidationError."""
    bad = {k: v for k, v in VALID_BASE.items() if k != "root_cause_detail"}
    with pytest.raises(ValidationError) as exc_info:
        RCACreate(**bad)
    errors = exc_info.value.errors()
    fields = [e["loc"][0] for e in errors]
    assert "root_cause_detail" in fields


# ---------------------------------------------------------------------------
# TEST 3 — root_cause_detail under 20 chars raises ValidationError
# ---------------------------------------------------------------------------

def test_short_root_cause_detail_raises() -> None:
    """root_cause_detail shorter than 20 characters must raise ValidationError."""
    bad = {**VALID_BASE, "root_cause_detail": "Too short"}  # 9 chars
    with pytest.raises(ValidationError) as exc_info:
        RCACreate(**bad)
    errors = exc_info.value.errors()
    fields = [e["loc"][0] for e in errors]
    assert "root_cause_detail" in fields


# ---------------------------------------------------------------------------
# TEST 4 — fix_applied under 10 chars raises ValidationError
# ---------------------------------------------------------------------------

def test_short_fix_applied_raises() -> None:
    """fix_applied shorter than 10 characters must raise ValidationError."""
    bad = {**VALID_BASE, "fix_applied": "Patched"}  # 7 chars
    with pytest.raises(ValidationError) as exc_info:
        RCACreate(**bad)
    errors = exc_info.value.errors()
    fields = [e["loc"][0] for e in errors]
    assert "fix_applied" in fields


# ---------------------------------------------------------------------------
# TEST 5 — prevention_steps under 10 chars raises ValidationError
# ---------------------------------------------------------------------------

def test_short_prevention_steps_raises() -> None:
    """prevention_steps shorter than 10 characters must raise ValidationError."""
    bad = {**VALID_BASE, "prevention_steps": "Monitor"}  # 7 chars
    with pytest.raises(ValidationError) as exc_info:
        RCACreate(**bad)
    errors = exc_info.value.errors()
    fields = [e["loc"][0] for e in errors]
    assert "prevention_steps" in fields


# ---------------------------------------------------------------------------
# TEST 6 — incident_end before incident_start raises ValidationError
# ---------------------------------------------------------------------------

def test_incident_end_before_start_raises() -> None:
    """incident_end that precedes incident_start must raise ValidationError."""
    bad = {
        **VALID_BASE,
        "incident_start": datetime(2024, 1, 15, 11, 0, 0, tzinfo=timezone.utc),
        "incident_end": datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc),  # 1 hr before
    }
    with pytest.raises(ValidationError) as exc_info:
        RCACreate(**bad)
    # The model-level validator message should mention incident_end
    assert "incident_end must be after incident_start" in str(exc_info.value)


# ---------------------------------------------------------------------------
# TEST 7 — Invalid root_cause_category (e.g. "FIRE") raises ValidationError
# ---------------------------------------------------------------------------

def test_invalid_root_cause_category_raises() -> None:
    """An unlisted category value must raise a ValidationError from the Literal type."""
    bad = {**VALID_BASE, "root_cause_category": "FIRE"}
    with pytest.raises(ValidationError) as exc_info:
        RCACreate(**bad)
    errors = exc_info.value.errors()
    fields = [e["loc"][0] for e in errors]
    assert "root_cause_category" in fields


# ---------------------------------------------------------------------------
# TEST 8 — All valid root_cause_category values pass
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "category",
    ["DATABASE", "NETWORK", "APPLICATION", "CACHE", "QUEUE", "INFRASTRUCTURE", "UNKNOWN"],
)
def test_all_valid_categories_pass(category: str) -> None:
    """Every category in the Literal set must be accepted without error."""
    rca = RCACreate(**{**VALID_BASE, "root_cause_category": category})
    assert rca.root_cause_category == category
