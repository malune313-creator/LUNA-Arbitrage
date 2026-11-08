# LUNA MDI Core Prototype

This directory contains the first executable prototype for the LUNA Market Data Intelligence (MDI) workstream.

## Scope

The prototype implements only the deterministic control-plane core for one exchange/capability pair:
- ordered path eligibility by P1/P2/P3 priority;
- strict capability filtering;
- one active path per controller;
- sequential failover after a reported invalid/failed active path;
- policy-blocked and unsupported paths are not selected again;
- controlled P1 failback after a configurable success streak and stability interval;
- independent controller instances for different exchanges/capabilities.

It contains no network client, no exchange-specific adapter, no REST/WebSocket session, no persistence, no production event bus and no live trading capability. Adapter code must report validated outcomes to this controller; the controller itself does not decide whether raw payloads are valid.

## Layout

- `luna_mdi/models.py`: typed path, failure and transition models.
- `luna_mdi/controller.py`: deterministic path state machine.
- `tests/test_controller.py`: offline unit tests.

## Run tests

From this directory:

```bash
PYTHONPATH=. python -m unittest discover -s tests -v
```

The prototype intentionally uses only the Python standard library. This avoids imposing a dependency or runtime decision before the existing LUNA source package is synchronized and reviewed.

## Important limitations before production

1. Add Retry-After-aware cooldown scheduling and explicit recovery probes for P2/P3.
2. Add asynchronous adapter lifecycle and transport supervision.
3. Add a capability-specific validity contract and freshness thresholds.
4. Add order-book snapshot/sequence resynchronization; never infer continuity from a REST snapshot.
5. Add metrics, bounded queues, backpressure and durable raw evidence.
6. Add integration with the existing LUNA feed hub only after its actual source code is available in the repository and reviewed.
7. Add tests for concurrent events, timer races, restart recovery and common-mode failures.

This is a prototype and must not be treated as production-ready or connected to a live strategy.