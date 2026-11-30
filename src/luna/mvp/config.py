"""MVP configuration from environment variables. Validated at startup; no silent defaults for risk limits.

Starting balances are NOT configurable: the paper ledger fixes them to luna.paper_config.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Mapping

from luna.nobitex_rest import BASE_URL
from luna.paper_config import MIN_ENTRY


class ConfigError(ValueError):
    pass


def _is_loopback(host: str) -> bool:
    return host in ("127.0.0.1", "localhost", "::1")


def _int(env: Mapping[str, str], key: str, default: str) -> int:
    raw = env.get(key, default)
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{key} is not an integer: {raw!r}") from exc


def _dec(env: Mapping[str, str], key: str, default: str) -> Decimal:
    raw = env.get(key, default)
    try:
        value = Decimal(raw)
    except (InvalidOperation, ValueError) as exc:
        raise ConfigError(f"{key} is not a decimal: {raw!r}") from exc
    if not value.is_finite():
        raise ConfigError(f"{key} must be finite")
    return value


@dataclass(frozen=True, slots=True)
class MvpConfig:
    state_dir: Path
    poll_seconds: Decimal = Decimal("1")
    request_budget_per_minute: int = 300                  # ceiling, not a target: order book limit (owner table, 2026-11-28)
    feed_mode: str = "rest"                               # "rest" (default) or "ws" (WebSocket with REST fallback)
    ws_url: str = "wss://ws.nobitex.ir/connection/websocket"
    ws_max_age_ms: int = 10_000                           # a WS book older than this is not used
    ws_min_books: int = 100                               # below this many fresh WS books, fall back to REST
    base_url: str = BASE_URL
    allow_http: bool = False
    # Official Nobitex taker fee, base 30-day tier (nobitex.ir/pricing; operator copy read 2026-11-23). Arbitrage
    # always takes liquidity, so the taker rate applies to every leg. Higher VIP tiers need volume we do not have.
    fee_taker_irt: Decimal = Decimal("0.0025")            # 0.25% on rial (toman) markets
    fee_taker_usdt: Decimal = Decimal("0.0013")           # 0.13% on USDT markets
    min_entry_irt: Decimal = MIN_ENTRY["IRT"]             # rial
    min_entry_usdt: Decimal = MIN_ENTRY["USDT"]
    max_cycle_loss_ratio: Decimal = Decimal("0.005")      # proposal, per cycle, of allocated capital
    max_daily_loss_irt: Decimal = Decimal("1000000")      # rial, proposal
    max_daily_loss_usdt: Decimal = Decimal("1")           # USDT, proposal
    max_consecutive_failures: int = 5
    max_trade_irt: Decimal = Decimal("10000000")          # rial per trade (NEXUS proposal: 10% of start)
    max_trade_usdt: Decimal = Decimal("10")               # USDT per trade (NEXUS proposal: 10% of start)
    min_edge_ratio: Decimal = Decimal("0")                # net profit / stake required to trade; 0 = positive only (owner sets)
    market_cooldown_seconds: Decimal = Decimal("0")       # DECISION-9 (owner, 2026-11-29): no time cooldown; 0 disables it
    max_silence_ms: int = 30_000                          # feed liveness per market
    log_max_bytes: int = 20_000_000                       # per live log file; one rotation kept
    market_rules_path: Path | None = None                 # operator-verified rules; None = nothing executable
    market_metadata_path: Path | None = None              # canonical active-market + fee metadata; None = nothing executable
    dashboard_host: str = "127.0.0.1"
    dashboard_port: int = 8080
    dashboard_token: str | None = None                   # required when bound beyond loopback

    def __post_init__(self) -> None:
        if self.feed_mode not in ("rest", "ws"):
            raise ConfigError("LUNA_FEED_MODE must be rest or ws")
        if self.ws_max_age_ms <= 0 or self.ws_min_books <= 0:
            raise ConfigError("ws_max_age_ms and ws_min_books must be positive")
        if self.poll_seconds < 1:
            raise ConfigError("LUNA_POLL_SECONDS must be at least 1")
        if not 1 <= self.request_budget_per_minute <= 300:
            raise ConfigError("LUNA_REQUEST_BUDGET_PER_MINUTE must be between 1 and 300")
        if not self.base_url.startswith("https://") and not self.allow_http:
            raise ConfigError("LUNA_BASE_URL must be https (LUNA_ALLOW_HTTP=1 only for local tests)")
        for name in ("fee_taker_irt", "fee_taker_usdt"):
            if not (Decimal("0") <= getattr(self, name) < Decimal("1")):
                raise ConfigError(f"{name} must be in [0, 1)")
        for name in ("min_entry_irt", "min_entry_usdt", "max_cycle_loss_ratio",
                     "max_daily_loss_irt", "max_daily_loss_usdt"):
            if getattr(self, name) <= 0:
                raise ConfigError(f"{name} must be positive")
        if not (Decimal("0") < self.max_cycle_loss_ratio < Decimal("1")):
            raise ConfigError("max_cycle_loss_ratio must be in (0, 1)")
        for name in ("max_trade_irt", "max_trade_usdt"):
            if getattr(self, name) <= 0:
                raise ConfigError(f"{name} must be positive")
        if self.max_trade_irt < self.min_entry_irt or self.max_trade_usdt < self.min_entry_usdt:
            raise ConfigError("per-trade caps must be at least the minimum entry")
        if not (Decimal("0") <= self.min_edge_ratio < Decimal("1")):
            raise ConfigError("LUNA_MIN_EDGE_RATIO must be in [0, 1)")
        if self.market_cooldown_seconds < 0:
            raise ConfigError("LUNA_MARKET_COOLDOWN_SECONDS must be >= 0")
        if self.max_consecutive_failures < 1:
            raise ConfigError("LUNA_MAX_CONSECUTIVE_FAILURES must be at least 1")
        if self.log_max_bytes < 1_000:
            raise ConfigError("LUNA_LOG_MAX_BYTES must be at least 1000")
        if self.max_silence_ms < 1:
            raise ConfigError("max_silence_ms must be positive")
        if not (0 <= self.dashboard_port <= 65535):
            raise ConfigError("dashboard port out of range")
        if not _is_loopback(self.dashboard_host) and not self.dashboard_token:
            raise ConfigError("LUNA_DASHBOARD_TOKEN is required when the dashboard is not on loopback")

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "MvpConfig":
        state = env.get("LUNA_STATE_DIR")
        if not state:
            raise ConfigError("LUNA_STATE_DIR is required")
        return cls(
            state_dir=Path(state),
            poll_seconds=_dec(env, "LUNA_POLL_SECONDS", "1"),
            request_budget_per_minute=_int(env, "LUNA_REQUEST_BUDGET_PER_MINUTE", 300),
            feed_mode=env.get("LUNA_FEED_MODE", "rest").strip().lower(),
            ws_url=env.get("LUNA_WS_URL", "wss://ws.nobitex.ir/connection/websocket"),
            ws_max_age_ms=_int(env, "LUNA_WS_MAX_AGE_MS", 10_000),
            ws_min_books=_int(env, "LUNA_WS_MIN_BOOKS", 100),
            base_url=env.get("LUNA_BASE_URL", BASE_URL),
            allow_http=env.get("LUNA_ALLOW_HTTP", "0") == "1",
            market_rules_path=Path(env["LUNA_MARKET_RULES_PATH"]) if env.get("LUNA_MARKET_RULES_PATH") else None,
            market_metadata_path=Path(env["LUNA_MARKET_METADATA_PATH"]) if env.get("LUNA_MARKET_METADATA_PATH") else None,
            fee_taker_irt=_dec(env, "LUNA_FEE_TAKER_IRT", "0.0025"),
            fee_taker_usdt=_dec(env, "LUNA_FEE_TAKER_USDT", "0.0013"),
            max_cycle_loss_ratio=_dec(env, "LUNA_MAX_CYCLE_LOSS_RATIO", "0.005"),
            max_daily_loss_irt=_dec(env, "LUNA_MAX_DAILY_LOSS_IRT", "1000000"),
            max_daily_loss_usdt=_dec(env, "LUNA_MAX_DAILY_LOSS_USDT", "1"),
            max_consecutive_failures=_int(env, "LUNA_MAX_CONSECUTIVE_FAILURES", "5"),
            max_trade_irt=_dec(env, "LUNA_MAX_TRADE_IRT", "10000000"),
            max_trade_usdt=_dec(env, "LUNA_MAX_TRADE_USDT", "10"),
            market_cooldown_seconds=_dec(env, "LUNA_MARKET_COOLDOWN_SECONDS", "0"),
            min_edge_ratio=_dec(env, "LUNA_MIN_EDGE_RATIO", "0"),
            log_max_bytes=_int(env, "LUNA_LOG_MAX_BYTES", "20000000"),
            dashboard_host=env.get("LUNA_DASHBOARD_HOST", "127.0.0.1"),
            dashboard_port=_int(env, "LUNA_DASHBOARD_PORT", "8080"),
            dashboard_token=(env.get("LUNA_DASHBOARD_TOKEN") or None),
        )

    @property
    def ledger_path(self) -> Path: return self.state_dir / "ledger.json"
    @property
    def status_path(self) -> Path: return self.state_dir / "status.json"
    @property
    def records_path(self) -> Path: return self.state_dir / "opportunities.jsonl"
    @property
    def audit_path(self) -> Path: return self.state_dir / "audit.jsonl"
    @property
    def dedupe_path(self) -> Path: return self.state_dir / "dedupe.json"
    @property
    def halts_path(self) -> Path: return self.state_dir / "halts.sqlite"
    @property
    def kill_switch_path(self) -> Path: return self.state_dir / "STOP"
