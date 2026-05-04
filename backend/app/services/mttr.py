"""
mttr.py — Mean Time To Repair calculation utility.
Kept as a pure function with no external dependencies to allow easy unit testing.
"""

from datetime import datetime


def calculate_mttr(start_time: datetime, end_time: datetime) -> float:
    """
    Calculate Mean Time To Repair (MTTR) in minutes.

    Args:
        start_time: UTC datetime when the incident was first detected (OPEN state).
        end_time:   UTC datetime when the incident was resolved and closed.

    Returns:
        MTTR value in minutes, rounded to 2 decimal places.

    Raises:
        ValueError: If end_time is not after start_time.
    """
    if end_time <= start_time:
        raise ValueError(
            f"end_time ({end_time!r}) must be after start_time ({start_time!r})"
        )
    delta = end_time - start_time
    return round(delta.total_seconds() / 60, 2)
