# Design Decisions & Software Patterns

To ensure the Incident Management System is maintainable and extensible, we heavily relied on established Object-Oriented design patterns within the FastAPI architecture.

## 1. Strategy Pattern (Alerting Engine)

Different types of failures require different response mechanisms. A P0 failure requires immediate paging, while a P3 failure only requires a dashboard log.

- **Problem**: A giant `if/elif` block checking severities becomes unmaintainable and violates the Open/Closed Principle.
- **Solution**: We implemented the **Strategy Pattern** in `app/services/alerting.py`.
- **Implementation**:
  - Defined an abstract base class `AlertStrategy`.
  - Created concrete implementations: `P0AlertStrategy`, `P1AlertStrategy`, `P2AlertStrategy`, and `P3AlertStrategy`.
  - A factory function `get_alert_strategy(severity)` returns the correct instance at runtime.
- **Benefit**: If we add a new "P4" severity in the future, we simply create a new strategy class without touching existing alerting logic.

## 2. State Pattern (Incident Lifecycle)

Work items (incidents) must move through a strict lifecycle: `OPEN` -> `INVESTIGATING` -> `RESOLVED` -> `CLOSED`.

- **Problem**: Engineers might accidentally skip states or try to close an incident without submitting a Root Cause Analysis (RCA).
- **Solution**: We implemented a centralized **State Machine** in `app/services/state_machine.py`.
- **Implementation**:
  - A dictionary `_VALID_TRANSITIONS` acts as the source of truth for allowed state changes.
  - The `transition_work_item()` function acts as a guard. If a user attempts an invalid transition (e.g., `RESOLVED` -> `OPEN`), it raises an explicit `InvalidTransitionError`.
  - To transition to `CLOSED`, the state machine actively queries the database to ensure a valid `RCA` record exists. If not, it raises an `RCARequiredError`.
- **Benefit**: Business logic regarding incident flow is centralized and guaranteed, preventing invalid data states in PostgreSQL.

## 3. Exponential Backoff (Resilience)

Distributed systems are inherently prone to transient network failures.

- **Decision**: All database write operations (PostgreSQL, MongoDB, Redis) are wrapped in a 3-attempt retry loop with a fixed 500ms sleep backoff.
- **Benefit**: If MongoDB briefly drops connections during a burst, the background worker will pause and retry, preventing data loss for raw signal telemetry.
