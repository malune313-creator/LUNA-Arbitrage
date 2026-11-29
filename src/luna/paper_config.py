"""Paper account configuration. Paper only: these are simulated balances, not exchange data.

IRT is stored in rial (Nobitex API unit, D-12). 1 toman = 10 rial. Observed 2026-11-23: the live /v3/orderbook lastTradePrice (rial) matches the app price (displayed in toman) within market movement; not an official statement (I8).
"""
from decimal import Decimal

TOMAN_PER_RIAL = Decimal("0.1")

# 10,000,000 toman = 100,000,000 rial
PAPER_START_IRT_RIAL = Decimal("100000000")
# 100 USDT
PAPER_START_USDT = Decimal("100")

# Hunter capital per origin = the paper account balance (the most a single trade may use).
HUNT_CAPITAL = {"IRT": PAPER_START_IRT_RIAL, "USDT": PAPER_START_USDT}
# Minimum entry per trade: 100,000 toman = 1,000,000 rial; USDT floor derived from the recorded rate (UNVERIFIED).
# Max age of a book (ms, receive time) for the hunter path (R-2). Matches the feed gate liveness default.
HUNT_MAX_BOOK_AGE_MS = 5_000  # DECISION-7 (owner, 2026-11-28): books at most 5 s old; was 30 s before the wiring
MIN_ENTRY = {"IRT": Decimal("1000000"), "USDT": Decimal("0.37")}
