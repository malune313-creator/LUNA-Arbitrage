"""Deterministic stream-integrity checks shared by all in-scope exchanges."""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class IntegrityResult:
    accepted: bool
    duplicate: bool
    timestamp_regression: bool
    sequence_regression: bool
    sequence_gap: Optional[int]
    future_dated: bool
    reason: str


class StreamIntegrityMonitor:
    """Track timestamp and optional sequence continuity for one venue/symbol.

    Sequence gaps are rejected by default and do not advance monitor state.
    A venue-specific adapter may select report-only mode only when authoritative
    documentation or repeatable evidence establishes that its sequence is sparse
    rather than contiguous. A rejected gap requires snapshot reconciliation.
    """

    def __init__(
        self, max_future_skew_ms=5000, require_sequence=False,
        reject_sequence_gaps=True, max_age_ms=None,
    ):
        # max_age_ms is accepted temporarily for caller compatibility but is
        # intentionally not used: exchange lastUpdate is book-change time, not a heartbeat.
        if max_age_ms is not None and (
            isinstance(max_age_ms, bool) or not isinstance(max_age_ms, int) or max_age_ms <= 0
        ):
            raise ValueError("max_age_ms compatibility value must be a positive integer")
        if isinstance(max_future_skew_ms, bool) or not isinstance(max_future_skew_ms, int) or max_future_skew_ms < 0:
            raise ValueError("max_future_skew_ms must be a non-negative integer")
        if not isinstance(require_sequence, bool):
            raise ValueError("require_sequence must be a boolean")
        if not isinstance(reject_sequence_gaps, bool):
            raise ValueError("reject_sequence_gaps must be a boolean")
        self.max_future_skew_ms = max_future_skew_ms
        self.require_sequence = require_sequence
        self.reject_sequence_gaps = reject_sequence_gaps
        self.last_timestamp_ms = None
        self.last_sequence = None

    def observe(self, timestamp_ms, received_timestamp_ms, sequence=None):
        for value, field in (
            (timestamp_ms, "timestamp_ms"),
            (received_timestamp_ms, "received_timestamp_ms"),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{field} must be a positive integer")
        if sequence is not None and (
            isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0
        ):
            raise ValueError("sequence must be a non-negative integer")
        if self.require_sequence and sequence is None:
            raise ValueError("sequence is required for this stream")

        future_dated = timestamp_ms - received_timestamp_ms > self.max_future_skew_ms
        timestamp_regression = (
            self.last_timestamp_ms is not None
            and timestamp_ms < self.last_timestamp_ms
        )
        duplicate = (
            (
                sequence is not None
                and self.last_sequence is not None
                and sequence == self.last_sequence
            )
            or (
                sequence is None
                and self.last_timestamp_ms is not None
                and timestamp_ms == self.last_timestamp_ms
            )
        )
        sequence_regression = (
            sequence is not None
            and self.last_sequence is not None
            and sequence < self.last_sequence
        )
        sequence_gap = None
        if sequence is not None and self.last_sequence is not None:
            if sequence > self.last_sequence + 1:
                sequence_gap = sequence - self.last_sequence - 1

        reasons = []
        if future_dated:
            reasons.append("future_timestamp")
        if timestamp_regression:
            reasons.append("timestamp_regression")
        if sequence_regression:
            reasons.append("sequence_regression")
        if duplicate:
            reasons.append("duplicate")
        if sequence_gap is not None:
            reasons.append("sequence_gap")

        # A gap is a trust failure by default. Callers may opt into report-only
        # mode only when the venue's sequence semantics are known to be sparse.
        accepted = not (
            future_dated
            or timestamp_regression
            or sequence_regression
            or duplicate
            or (sequence_gap is not None and self.reject_sequence_gaps)
        )
        if accepted:
            self.last_timestamp_ms = timestamp_ms
            if sequence is not None:
                self.last_sequence = sequence

        return IntegrityResult(
            accepted=accepted,
            duplicate=duplicate,
            timestamp_regression=timestamp_regression,
            sequence_regression=sequence_regression,
            sequence_gap=sequence_gap,
            future_dated=future_dated,
            reason=",".join(reasons) if reasons else "ok",
        )

    def reset(self):
        """Reset stream state after an adapter has installed a fresh snapshot."""
        self.last_timestamp_ms = None
        self.last_sequence = None
