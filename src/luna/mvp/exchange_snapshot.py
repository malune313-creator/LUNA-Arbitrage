"""Nobitex public rules snapshot: parse, validate, store and diff. Paper-only, fail closed.

The snapshot keeps what the public API returned, unchanged, with its endpoint, fetch time and a
content hash. It never turns a precision value into a trading constraint:

* `amountPrecisions` and `pricePrecisions` are stored as raw strings only.
* `price_tick`, `quantity_step`, `min_quantity` stay None until a separate, owner-approved mapping
  exists. Their status is `UNKNOWN`.
* `minOrders` is kept raw. Its keys ("2", "13", "rls", "usdt") are not mapped to markets here.
* Fee tiers are kept as decimals. Only the base tier is named by the project configuration.

Nothing here reads the environment, opens a socket or places an order. Loading a snapshot cannot
make a market executable: `rules.load_verified_rules` still requires operator-verified constraints.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

from luna.min_notional_floor import MIN_ORDER_KEY_BY_QUOTE, quote_of

UNKNOWN = "UNKNOWN"
RAW_UNCONFIRMED = "API_RAW_UNCONFIRMED"
SCHEMA_VERSION = 1
PRECISION_KEYS = ("amountPrecisions", "pricePrecisions")
FEE_KEYS = ("takerFees", "makerFees", "takerFeesTether", "makerFeesTether", "levelVolumes")


class SnapshotError(ValueError):
    """Raised when a payload does not have the expected shape. The caller must not use it."""


def _dec(value: object, where: str) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise SnapshotError(f"{where}: not a decimal: {value!r}") from exc
    if not d.is_finite():
        raise SnapshotError(f"{where}: not finite: {value!r}")
    return d


@dataclass(frozen=True)
class MarketRow:
    symbol: str
    amount_precision_raw: str | None
    price_precision_raw: str | None
    # Explicitly unknown until an owner-approved mapping exists. Never derived from precision.
    price_tick: None = None
    quantity_step: None = None
    min_quantity: None = None
    price_tick_status: str = UNKNOWN
    quantity_step_status: str = UNKNOWN
    min_quantity_status: str = UNKNOWN

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "amount_precision_raw": self.amount_precision_raw,
            "price_precision_raw": self.price_precision_raw,
            "price_tick": None,
            "quantity_step": None,
            "min_quantity": None,
            "price_tick_status": self.price_tick_status,
            "quantity_step_status": self.quantity_step_status,
            "min_quantity_status": self.min_quantity_status,
        }


@dataclass(frozen=True)
class FeeSchedule:
    level_volumes: tuple[Decimal, ...]
    taker_fees: tuple[Decimal, ...]
    maker_fees: tuple[Decimal, ...]
    taker_fees_tether: tuple[Decimal, ...]
    maker_fees_tether: tuple[Decimal, ...]

    def to_dict(self) -> dict:
        return {
            "level_volumes": [str(x) for x in self.level_volumes],
            "taker_fees": [str(x) for x in self.taker_fees],
            "maker_fees": [str(x) for x in self.maker_fees],
            "taker_fees_tether": [str(x) for x in self.taker_fees_tether],
            "maker_fees_tether": [str(x) for x in self.maker_fees_tether],
        }


@dataclass(frozen=True)
class RulesSnapshot:
    schema_version: int
    endpoint: str
    fetched_at_ms: int
    content_sha256: str
    markets: dict[str, MarketRow]
    fees: FeeSchedule
    raw_min_orders: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "endpoint": self.endpoint,
            "fetched_at_ms": self.fetched_at_ms,
            "content_sha256": self.content_sha256,
            "markets": {s: m.to_dict() for s, m in sorted(self.markets.items())},
            "fees": self.fees.to_dict(),
            "raw_min_orders": dict(sorted(self.raw_min_orders.items())),
        }


def _canonical_hash(doc: dict) -> str:
    blob = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _precision_map(doc: dict, key: str) -> dict[str, str]:
    block = doc.get(key)
    if not isinstance(block, dict) or not block:
        raise SnapshotError(f"{key}: missing or empty")
    out: dict[str, str] = {}
    for symbol, value in block.items():
        if not isinstance(symbol, str) or not symbol:
            raise SnapshotError(f"{key}: bad symbol {symbol!r}")
        _dec(value, f"{key}[{symbol}]")  # shape check only; the value is not used for trading
        out[symbol] = str(value)
    return out


def _fees(doc: dict) -> FeeSchedule:
    block = doc.get("tradingFees")
    if not isinstance(block, dict):
        raise SnapshotError("tradingFees: missing")
    for key in FEE_KEYS:
        if not isinstance(block.get(key), list) or not block[key]:
            raise SnapshotError(f"tradingFees.{key}: missing or empty")
    lengths = {len(block[k]) for k in FEE_KEYS}
    if len(lengths) != 1:
        raise SnapshotError("tradingFees: tier lists differ in length")
    conv = lambda key: tuple(_dec(x, f"tradingFees.{key}") for x in block[key])  # noqa: E731
    fees = FeeSchedule(conv("levelVolumes"), conv("takerFees"), conv("makerFees"),
                       conv("takerFeesTether"), conv("makerFeesTether"))
    if any(x < 0 for x in fees.taker_fees + fees.maker_fees + fees.taker_fees_tether + fees.maker_fees_tether):
        raise SnapshotError("tradingFees: negative fee")
    return fees


def _options_object(doc: dict) -> dict:
    """The public envelope is {"status": "ok", ..., "nobitex": {...}}; the fields live in `nobitex`.

    Same envelope as luna.nobitex_options.parse_nobitex_options, so both readers agree on one shape.
    """
    from luna.nobitex_options import NobitexOptionsError, options_object
    try:
        return dict(options_object(doc))
    except NobitexOptionsError as exc:
        raise SnapshotError(str(exc)) from exc


def parse_rules_snapshot(doc: object, *, endpoint: str, fetched_at_ms: int) -> RulesSnapshot:
    """Validate a decoded API payload and return an immutable snapshot. Raises SnapshotError."""
    if not isinstance(doc, dict):
        raise SnapshotError("payload is not an object")
    if not isinstance(endpoint, str) or not endpoint.strip():
        raise SnapshotError("endpoint is required")
    if not isinstance(fetched_at_ms, int) or fetched_at_ms <= 0:
        raise SnapshotError("fetched_at_ms must be a positive integer")
    options = _options_object(doc)
    amount = _precision_map(options, "amountPrecisions")
    price = _precision_map(options, "pricePrecisions")
    markets: dict[str, MarketRow] = {}
    for symbol in sorted(set(amount) | set(price)):
        markets[symbol] = MarketRow(symbol, amount.get(symbol), price.get(symbol))
    raw_min = options.get("minOrders", {})
    if not isinstance(raw_min, dict):
        raise SnapshotError("minOrders: not an object")
    raw_min_orders = {str(k): str(v) for k, v in raw_min.items()}
    return RulesSnapshot(
        schema_version=SCHEMA_VERSION,
        endpoint=endpoint.strip(),
        fetched_at_ms=fetched_at_ms,
        content_sha256=_canonical_hash(doc),
        markets=markets,
        fees=_fees(options),
        raw_min_orders=raw_min_orders,
    )


def _dec_tuple(values: object, where: str) -> tuple[Decimal, ...]:
    if not isinstance(values, list):
        raise SnapshotError(f"{where}: not a list")
    return tuple(_dec(x, where) for x in values)


def load_snapshot(path: Path) -> RulesSnapshot | None:
    """Rebuild a stored snapshot from its JSON file. Returns None when the file is absent.

    Raises SnapshotError when the file exists but is unreadable or inconsistent. The caller must not
    treat a corrupt file as a valid baseline.
    """
    path = Path(path)
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SnapshotError(f"{path.name}: unreadable: {exc}") from exc
    if not isinstance(raw, dict) or raw.get("schema_version") != SCHEMA_VERSION:
        raise SnapshotError(f"{path.name}: unknown schema")
    try:
        markets = {
            sym: MarketRow(
                symbol=m["symbol"],
                amount_precision_raw=m["amount_precision_raw"],
                price_precision_raw=m["price_precision_raw"],
                price_tick_status=m["price_tick_status"],
                quantity_step_status=m["quantity_step_status"],
                min_quantity_status=m["min_quantity_status"],
            )
            for sym, m in raw["markets"].items()
        }
        f = raw["fees"]
        fees = FeeSchedule(
            level_volumes=_dec_tuple(f["level_volumes"], "fees.level_volumes"),
            taker_fees=_dec_tuple(f["taker_fees"], "fees.taker_fees"),
            maker_fees=_dec_tuple(f["maker_fees"], "fees.maker_fees"),
            taker_fees_tether=_dec_tuple(f["taker_fees_tether"], "fees.taker_fees_tether"),
            maker_fees_tether=_dec_tuple(f["maker_fees_tether"], "fees.maker_fees_tether"),
        )
        return RulesSnapshot(
            schema_version=raw["schema_version"],
            endpoint=raw["endpoint"],
            fetched_at_ms=raw["fetched_at_ms"],
            content_sha256=raw["content_sha256"],
            markets=markets,
            fees=fees,
            raw_min_orders=dict(raw["raw_min_orders"]),
        )
    except (KeyError, TypeError) as exc:
        raise SnapshotError(f"{path.name}: missing or malformed field: {exc}") from exc


def fee_mismatches(snapshot: RulesSnapshot, *, taker_irt: Decimal, taker_usdt: Decimal) -> list[str]:
    """Compare the base taker tier in the snapshot with the configured rates (percent units in the API).

    Returns human-readable mismatches. Empty means agreement. Does not change any value.
    """
    problems: list[str] = []
    base_irt = snapshot.fees.taker_fees[0] / Decimal(100)
    base_usdt = snapshot.fees.taker_fees_tether[0] / Decimal(100)
    if base_irt != taker_irt:
        problems.append(f"IRT taker base tier {base_irt} differs from configured {taker_irt}")
    if base_usdt != taker_usdt:
        problems.append(f"USDT taker base tier {base_usdt} differs from configured {taker_usdt}")
    return problems


def save_snapshot(snapshot: RulesSnapshot, path: Path) -> None:
    """Write atomically: temp file in the same directory, then rename."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(snapshot.to_dict(), ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def diff_snapshots(old: RulesSnapshot, new: RulesSnapshot) -> dict:
    """Report what changed between two snapshots. Read-only; the result is for review, not trading."""
    added = sorted(set(new.markets) - set(old.markets))
    removed = sorted(set(old.markets) - set(new.markets))
    changed = sorted(
        s for s in set(old.markets) & set(new.markets)
        if (old.markets[s].amount_precision_raw, old.markets[s].price_precision_raw)
        != (new.markets[s].amount_precision_raw, new.markets[s].price_precision_raw)
    )
    return {
        "content_changed": old.content_sha256 != new.content_sha256,
        "markets_added": added,
        "markets_removed": removed,
        "precision_changed": changed,
        "fees_changed": old.fees != new.fees,
        "min_orders_changed": old.raw_min_orders != new.raw_min_orders,
    }


# Quote hub -> key used by the public minOrders map (same mapping as tools/nobitex_market_rules/extract.py).
OWNER_STATUS = "OPERATOR_CONFIRMED"
MIN_QUANTITY_STATUS = "UNKNOWN"


MIN_QUANTITY_MODES = (MIN_QUANTITY_STATUS, "VALUE_BASED_MINIMUM")


def build_owner_rules_document(snapshot: RulesSnapshot, *, decision_id: str, source: str,
                               symbols: list[str], min_quantity_mode: str = MIN_QUANTITY_STATUS) -> dict:
    """Rules document for LUNA_MARKET_RULES_PATH, built from the owner decision of 2026-11-27.

    Owner decision: amountPrecisions is the quantity step and pricePrecisions is the price tick.
    Default mode UNKNOWN: min_quantity is NOT in the public response, so it is written as null with
    status UNKNOWN, and rules.load_verified_rules excludes every market written this way.

    Mode VALUE_BASED_MINIMUM (DECISION-8): min_quantity is null with status VALUE_BASED_MINIMUM.
    The document never contains an owner_activation block, so load_verified_rules keeps these
    markets excluded until the owner adds that block by hand. Drafts built here are not activated.

    Raises SnapshotError for an unknown symbol or a missing precision, rather than writing a guess.
    """
    if not decision_id.strip() or not source.strip():
        raise SnapshotError("decision_id and source are required")
    if min_quantity_mode not in MIN_QUANTITY_MODES:
        raise SnapshotError(f"unknown min_quantity_mode: {min_quantity_mode!r}")
    markets = []
    for symbol in symbols:
        row = snapshot.markets.get(symbol)
        if row is None or row.amount_precision_raw is None or row.price_precision_raw is None:
            raise SnapshotError(f"{symbol}: precision missing in snapshot")
        quote = quote_of(symbol)
        if quote is None:
            raise SnapshotError(f"{symbol}: unknown quote")
        raw_min = snapshot.raw_min_orders.get(MIN_ORDER_KEY_BY_QUOTE[quote])
        if raw_min is None:
            raise SnapshotError(f"{symbol}: minOrders has no {MIN_ORDER_KEY_BY_QUOTE[quote]!r} entry")
        markets.append({
            "symbol": symbol,
            "tick_size": row.price_precision_raw,
            "step_size": row.amount_precision_raw,
            "min_quantity": None,
            "min_notional": raw_min,
            "verification": {
                "tick_size": OWNER_STATUS,
                "step_size": OWNER_STATUS,
                "min_quantity": min_quantity_mode,
                "min_notional": OWNER_STATUS,
            },
            "source": f"{decision_id}: {source}; snapshot sha256 {snapshot.content_sha256}",
        })
    return {"schema": "luna.market_rules.v1", "decision_id": decision_id,
            "snapshot_sha256": snapshot.content_sha256, "markets": markets}
