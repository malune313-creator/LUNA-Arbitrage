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
    stale: bool
    reason: str


class StreamIntegrityMonitor:
    """Track timestamp and optional sequence continuity for one venue/symbol.

    Sequence gaps are reported, not silently repaired. A venue-specific adapter
    must establish whether its sequence is contiguous before treating a gap as
    packet loss and requesting a fresh snapshot.
    """

    def __init__(self, max_age_ms=5000, require_sequence=False):
        if isinstance(max_age_ms, bool) or not isinstance(max_age_ms, int) or max_age_ms <= 0:
            raise ValueError("max_age_ms must be a positive integer")
        self.max_age_ms = max_age_ms
        self.require_sequence = require_sequence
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

        stale = received_timestamp_ms - timestamp_ms > self.max_age_ms
        timestamp_regression = (
            self.last_timestamp_ms is not None
            and timestamp_ms < self.last_timestamp_ms
        )
        duplicate = (
            self.last_timestamp_ms is not None
            and timestamp_ms == self.last_timestamp_ms
            and (sequence is None or sequence == self.last_sequence)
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
        if stale:
            reasons.append("stale")
        if timestamp_regression:
            reasons.append("timestamp_regression")
        if sequence_regression:
            reasons.append("sequence_regression")
        if duplicate:
            reasons.append("duplicate")
        if sequence_gap is not None:
            reasons.append("sequence_gap")

        accepted = not (stale or timestamp_regression or sequence_regression or duplicate)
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
            stale=stale,
            reason=",".join(reasons) if reasons else "ok",
        )

    def reset(self):
        """Reset stream state after an adapter has installed a fresh snapshot."""
        self.last_timestamp_ms = None
        self.last_sequence = None
