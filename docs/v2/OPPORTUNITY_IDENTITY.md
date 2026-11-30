# LUNA V2 — Opportunity Identity and Re-entry

An opportunity instance is uniquely determined by:
- canonical directed route identity;
- the sorted market snapshot/version set used to price the route;
- the explicit configuration/model version.

The opportunity ID is a SHA-256 digest of these deterministic inputs. A later market snapshot on the same route creates a different opportunity ID. The in-process admission guard prevents a second reservation of the same active opportunity instance, but does not permanently blacklist the route.

If a route is marked unreconciled after an incomplete paper cycle, new instances on that route are blocked until reconciliation is explicitly recorded.

This module is an in-process baseline only. Durable reservations, atomic portfolio locking, multi-process coordination, persisted residual inventory and crash recovery require the portfolio/repository layer and integration tests. It is not an exchange execution control.
