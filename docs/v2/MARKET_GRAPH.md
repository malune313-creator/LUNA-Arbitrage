# LUNA V2 — Directed Market Graph Builder

Every validated Spot market contributes two directed conversion edges:
- quote asset → base asset (buy base using asks);
- base asset → quote asset (sell base using bids).

The graph builder only translates explicit market metadata into directed edges. It does not assert that a market is active, liquid, fresh, tradable, profitable, or compliant with minimums. Those checks belong to market validation and opportunity evaluation.

Duplicate market symbols are rejected. Output ordering is deterministic.
