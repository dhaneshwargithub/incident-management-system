"""
alerting.py — Strategy Design Pattern (GoF) for priority-based alerting.

Design Pattern: STRATEGY PATTERN
─────────────────────────────────
This module implements the Strategy Design Pattern to decouple alert dispatch
logic from the incident creation pipeline. Each severity level (P0–P3) is
encapsulated in its own concrete strategy class, allowing the alerting behaviour
to be swapped at runtime without modifying client code.

Why Strategy Pattern?
  - Different component failures require different alert types (e.g., P0 for
    RDBMS failure pages the on-call engineer; P2 for Cache failure notifies
    the team channel).
  - New severity tiers or alert channels (Slack, PagerDuty, OpsGenie) can be
    added by creating a new concrete strategy — no existing code changes needed.
  - A factory function selects the correct strategy at runtime based on
    component type and signal severity (Open/Closed Principle).

Classes:
  AlertStrategy (ABC)     — abstract interface all strategies implement
  P0AlertStrategy         — CRITICAL: page on-call engineer
  P1AlertStrategy         — HIGH: escalate to team lead
  P2AlertStrategy         — MEDIUM: notify team channel
  P3AlertStrategy         — LOW: log to dashboard only

Factory:
  get_alert_strategy()    — selects concrete strategy by component + severity
"""

import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Severity priority map — lower number = higher priority
# ---------------------------------------------------------------------------

_SEVERITY_PRIORITY: dict[str, int] = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}

# Default component-type priorities (highest urgency for each type)
_COMPONENT_DEFAULT_SEVERITY: dict[str, str] = {
    "RDBMS": "P0",
    "API": "P1",
    "MCP": "P1",
    "CACHE": "P2",
    "QUEUE": "P2",
    "NOSQL": "P3",
}


# ---------------------------------------------------------------------------
# Abstract base strategy
# ---------------------------------------------------------------------------

class AlertStrategy(ABC):
    """Abstract base class for all alerting strategies."""

    @abstractmethod
    async def send_alert(self, work_item: object) -> None:
        """
        Send an alert for the given work item.

        Args:
            work_item: WorkItem ORM instance (or dict-like) with component_id
                       and title attributes.
        """


# ---------------------------------------------------------------------------
# Concrete strategies
# ---------------------------------------------------------------------------

class P0AlertStrategy(AlertStrategy):
    """Critical / on-call-page level alert for P0 incidents."""

    async def send_alert(self, work_item: object) -> None:
        """Log a P0 CRITICAL alert. In production, replace with PagerDuty / OpsGenie call."""
        component_id = getattr(work_item, "component_id", "UNKNOWN")
        title = getattr(work_item, "title", "No title")
        message = f"🚨 P0 CRITICAL ALERT | Component: {component_id} | {title}"
        logger.critical(message)


class P1AlertStrategy(AlertStrategy):
    """High-priority alert for P1 incidents — page on-call engineer."""

    async def send_alert(self, work_item: object) -> None:
        """Log a P1 HIGH alert."""
        component_id = getattr(work_item, "component_id", "UNKNOWN")
        title = getattr(work_item, "title", "No title")
        message = f"🔴 P1 HIGH ALERT | Component: {component_id} | {title}"
        logger.error(message)


class P2AlertStrategy(AlertStrategy):
    """Medium-priority alert for P2 incidents — notify team channel."""

    async def send_alert(self, work_item: object) -> None:
        """Log a P2 MEDIUM alert."""
        component_id = getattr(work_item, "component_id", "UNKNOWN")
        title = getattr(work_item, "title", "No title")
        message = f"🟡 P2 MEDIUM ALERT | Component: {component_id} | {title}"
        logger.warning(message)


class P3AlertStrategy(AlertStrategy):
    """Low-priority alert for P3 incidents — log to dashboard only."""

    async def send_alert(self, work_item: object) -> None:
        """Log a P3 LOW notification."""
        component_id = getattr(work_item, "component_id", "UNKNOWN")
        title = getattr(work_item, "title", "No title")
        message = f"🟢 P3 LOW | Component: {component_id} | {title}"
        logger.info(message)


# ---------------------------------------------------------------------------
# Factory function
# ---------------------------------------------------------------------------

def get_alert_strategy(component_type: str, severity: str) -> AlertStrategy:
    """
    Select the appropriate alert strategy based on component type and signal severity.

    Rules:
      - RDBMS  → P0 by default
      - API    → P1 by default
      - MCP    → P1 by default
      - CACHE  → P2 by default
      - QUEUE  → P2 by default
      - Others → P3 by default

    The HIGHER priority (lower number) of the component default and the
    incoming signal severity is always used.

    Args:
        component_type: Type string from SignalCreate.component_type.
        severity:       Severity string from SignalCreate.severity.

    Returns:
        Concrete AlertStrategy instance.
    """
    component_default = _COMPONENT_DEFAULT_SEVERITY.get(component_type.upper(), "P3")

    # Pick the severity with the highest priority (lowest numeric value)
    component_priority = _SEVERITY_PRIORITY.get(component_default, 3)
    signal_priority = _SEVERITY_PRIORITY.get(severity.upper(), 3)
    effective_priority = min(component_priority, signal_priority)

    strategy_map: dict[int, AlertStrategy] = {
        0: P0AlertStrategy(),
        1: P1AlertStrategy(),
        2: P2AlertStrategy(),
        3: P3AlertStrategy(),
    }
    return strategy_map.get(effective_priority, P3AlertStrategy())
