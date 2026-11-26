"""Structural simulation: monthly traded volume -> fee tier -> net profit (feedback loop).

SYNTHETIC. The tier schedule below is invented for the simulation and is NOT Nobitex's.
Nobitex's official base tier (taker IRT 0.25%, USDT 0.13%) is the only fee the paper path uses.
Whether higher volume lowers the fee on this account is UNVERIFIED and needs operator data
(account fee tier). Nothing here changes the paper path or enables any market.

Model, per month:
  volume_m   = capital * legs * cycles_per_month          (toman, IRT hub, approximate)
  fee_m      = schedule(volume_{m-1})                     (tier looked up on PREVIOUS month: lag)
  net_cycle  = capital * (gross_multiplier * (1 - fee_m) ** legs - 1)
  net_month  = net_cycle * cycles_per_month
  fee_bill_m = fee_m * volume_m

Deterministic: Decimal arithmetic, no randomness, no network, no environment reads.
Usage: python simulate.py
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN

ZERO = Decimal("0")
ONE = Decimal("1")

# Synthetic schedule: (monthly volume threshold in toman, taker rate). Sorted ascending.
# First entry is the base rate; the official base tier (0.25%) is the starting point.
SYNTHETIC_SCHEDULE: tuple[tuple[Decimal, Decimal], ...] = (
    (Decimal("0"), Decimal("0.0025")),
    (Decimal("10000000000"), Decimal("0.0020")),    # 10 billion toman / month
    (Decimal("40000000000"), Decimal("0.0015")),    # 40 billion toman / month
    (Decimal("100000000000"), Decimal("0.0010")),   # 100 billion toman / month
)


@dataclass(frozen=True)
class MonthRow:
    month: int
    prev_volume: Decimal
    fee_rate: Decimal
    volume: Decimal
    fee_bill: Decimal
    net_per_cycle: Decimal
    net_month: Decimal


def fee_for_volume(prev_volume: Decimal, schedule=SYNTHETIC_SCHEDULE) -> Decimal:
    """Rate of the highest threshold not above `prev_volume`. Fails closed on bad input."""
    if prev_volume < ZERO:
        raise ValueError("volume must be non-negative")
    rate = None
    for threshold, r in schedule:
        if prev_volume >= threshold:
            rate = r
    if rate is None:
        raise ValueError("schedule must start at volume 0")
    return rate


def simulate(
    *,
    capital: Decimal,
    legs: int,
    cycles_per_month: int,
    gross_return: Decimal,
    months: int = 12,
    schedule=SYNTHETIC_SCHEDULE,
    start_volume: Decimal = ZERO,
) -> list[MonthRow]:
    """Run the feedback loop. `gross_return` is the cycle's gross return before fees (e.g. 0.01)."""
    if capital <= ZERO or legs < 2 or cycles_per_month < 0 or months < 1:
        raise ValueError("invalid simulation parameters")
    if gross_return <= Decimal("-1"):
        raise ValueError("gross_return must be greater than -1")
    gross_multiplier = ONE + gross_return
    rows: list[MonthRow] = []
    prev_volume = start_volume
    for m in range(1, months + 1):
        rate = fee_for_volume(prev_volume, schedule)
        volume = capital * legs * cycles_per_month
        net_cycle = capital * (gross_multiplier * (ONE - rate) ** legs - ONE)
        rows.append(
            MonthRow(
                month=m,
                prev_volume=prev_volume,
                fee_rate=rate,
                volume=volume,
                fee_bill=(rate * volume).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN),
                net_per_cycle=net_cycle.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN),
                net_month=(net_cycle * cycles_per_month).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN),
            )
        )
        prev_volume = volume
    return rows


def implied_volume_for_bill(bill: Decimal, rate: Decimal) -> Decimal:
    """Volume that produces a given monthly fee bill at a given rate (check of the 100M example)."""
    if rate <= ZERO:
        raise ValueError("rate must be positive")
    return bill / rate


def break_even_gross(rate: Decimal, legs: int) -> Decimal:
    """Gross return per cycle at which net is zero for a flat fee rate: (1 - rate) ** -legs - 1."""
    return ONE / (ONE - rate) ** legs - ONE


def main() -> None:
    print("SYNTHETIC SCHEDULE. Not Nobitex's tiers. Output is structure, not a profit claim.\n")
    bill = Decimal("100000000")
    vol = implied_volume_for_bill(bill, Decimal("0.0025"))
    print(f"Check: fee bill {int(bill):,} toman at 0.25% implies monthly volume {int(vol):,} toman.\n")
    legs = 3
    print(f"Break-even gross return per cycle, {legs} legs (before any other cost):")
    for threshold, rate in SYNTHETIC_SCHEDULE:
        print(f"  volume >= {int(threshold):>16,}  fee {rate:>7}  break-even gross {break_even_gross(rate, legs):.6f}")
    print()
    rows = simulate(capital=Decimal("50000000"), legs=legs, cycles_per_month=2000,
                    gross_return=Decimal("0.0100"), months=12)
    print("Illustrative input: gross 1.00% per cycle, not an observed opportunity.")
    print(f"{'m':>2} {'prev_vol':>18} {'fee':>7} {'volume':>18} {'fee_bill':>16} {'net/cycle':>12} {'net/month':>16}")
    for r in rows:
        print(f"{r.month:>2} {int(r.prev_volume):>18,} {r.fee_rate:>7} {int(r.volume):>18,} "
              f"{int(r.fee_bill):>16,} {r.net_per_cycle:>12} {int(r.net_month):>16,}")


if __name__ == "__main__":
    main()
