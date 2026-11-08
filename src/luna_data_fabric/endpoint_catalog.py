from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class RoutePriority(StrEnum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class EvidenceLevel(StrEnum):
    OFFICIAL_DOCUMENTATION = "OFFICIAL_DOCUMENTATION"
    OFFICIAL_SDK = "OFFICIAL_SDK"
    COMMUNITY_ONLY = "COMMUNITY_ONLY"
    UNVERIFIED = "UNVERIFIED"


@dataclass(frozen=True, slots=True)
class EndpointCandidate:
    route_id: str
    venue: str
    capability: str
    priority: RoutePriority
    protocol: str
    endpoint: str
    channel: str | None
    evidence_level: EvidenceLevel
    evidence_url: str
    failure_domain: str
    implemented: bool = False
    contract_tested: bool = False
    notes: str = ""

    @property
    def selectable(self) -> bool:
        return (
            self.evidence_level in {
                EvidenceLevel.OFFICIAL_DOCUMENTATION,
                EvidenceLevel.OFFICIAL_SDK,
            }
            and self.implemented
            and self.contract_tested
        )


# These are research candidates, not enabled runtime routes. A candidate becomes
# selectable only after an adapter and its contract tests are committed.
ORDERBOOK_CANDIDATES: tuple[EndpointCandidate, ...] = (
    EndpointCandidate(
        "nobitex.orderbook.ws", "nobitex", "orderbook_stream", RoutePriority.P1,
        "centrifugo-websocket", "wss://ws.nobitex.ir/connection/websocket",
        "public:orderbook-{symbol}", EvidenceLevel.OFFICIAL_DOCUMENTATION,
        "https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md",
        "nobitex-public-service", notes="Requires snapshot/delta and offset reconciliation.",
    ),
    EndpointCandidate(
        "nobitex.orderbook.rest", "nobitex", "orderbook_snapshot", RoutePriority.P2,
        "https", "https://apiv2.nobitex.ir/v3/orderbook/{symbol}", None,
        EvidenceLevel.OFFICIAL_DOCUMENTATION,
        "https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md",
        "nobitex-public-service", notes="REST polling is degraded snapshot mode, not a delta stream.",
    ),
    EndpointCandidate(
        "wallex.orderbook.socketio", "wallex", "orderbook_stream", RoutePriority.P1,
        "socket.io-websocket", "https://api.wallex.ir", "{symbol}@sellDepth + {symbol}@buyDepth",
        EvidenceLevel.OFFICIAL_DOCUMENTATION, "https://api-docs.wallex.ir/",
        "wallex-api-origin", notes="Two side channels must be synchronized; exact current contract needs fixture verification.",
    ),
    EndpointCandidate(
        "wallex.orderbook.rest", "wallex", "orderbook_snapshot", RoutePriority.P2,
        "https", "https://api.wallex.ir/v1/depth?symbol={symbol}", None,
        EvidenceLevel.OFFICIAL_DOCUMENTATION, "https://api-docs.wallex.ir/",
        "wallex-api-origin",
    ),
    EndpointCandidate(
        "wallex.orderbook.all", "wallex", "orderbook_snapshot", RoutePriority.P3,
        "https", "https://api.wallex.ir/v2/depth/all", None,
        EvidenceLevel.OFFICIAL_DOCUMENTATION, "https://api-docs.wallex.ir/",
        "wallex-api-origin", notes="Bulk snapshot on same origin; not an independent failure domain.",
    ),
    EndpointCandidate(
        "bitpin.orderbook.ws.org", "bitpin", "orderbook_stream", RoutePriority.P1,
        "centrifugo-websocket", "wss://centrifugo.bitpin.org/connection/websocket",
        "orderbook:{symbol}", EvidenceLevel.OFFICIAL_SDK,
        "https://github.com/bitpin-dev/bitpin-sdk/blob/main/spec/bitpin.yaml",
        "bitpin-shared-api", notes="Official SDK specifies Centrifugo market orderbook channel.",
    ),
    EndpointCandidate(
        "bitpin.orderbook.rest.org", "bitpin", "orderbook_snapshot", RoutePriority.P2,
        "https", "https://api.bitpin.org/api/v1/mth/orderbook/{symbol}/", None,
        EvidenceLevel.OFFICIAL_SDK,
        "https://github.com/bitpin-dev/bitpin-sdk/blob/main/spec/bitpin.yaml",
        "bitpin-shared-api",
    ),
    EndpointCandidate(
        "bitpin.orderbook.rest.ir", "bitpin", "orderbook_snapshot", RoutePriority.P3,
        "https", "https://api.bitpin.ir/api/v1/mth/orderbook/{symbol}/", None,
        EvidenceLevel.OFFICIAL_SDK,
        "https://github.com/bitpin-dev/bitpin-sdk/blob/main/spec/bitpin.yaml",
        "bitpin-shared-api", notes="Alternate official domain; same API service family, not proven independent.",
    ),
    EndpointCandidate(
        "tabdeal.orderbook.ws", "tabdeal", "orderbook_stream", RoutePriority.P1,
        "websocket", "wss://api1.tabdeal.org/stream/",
        "{symbol}@depth@2000ms", EvidenceLevel.OFFICIAL_SDK,
        "https://github.com/Tabdeal-Exchange/tabdeal-python",
        "tabdeal-api1", notes="Spot SDK stream; adapter must confirm current Spot contract.",
    ),
    EndpointCandidate(
        "tabdeal.orderbook.rest", "tabdeal", "orderbook_snapshot", RoutePriority.P2,
        "https", "https://api1.tabdeal.org/r/api/v1/depth?symbol={symbol}", None,
        EvidenceLevel.OFFICIAL_SDK,
        "https://github.com/Tabdeal-Exchange/tabdeal-python",
        "tabdeal-api1",
    ),
    EndpointCandidate(
        "ramzinex.orderbook.combined", "ramzinex", "orderbook_snapshot", RoutePriority.P1,
        "https", "https://publicapi.ramzinex.com/exchange/api/v1.0/exchange/orderbooks/{pair_id}/buys_sells",
        None, EvidenceLevel.COMMUNITY_ONLY,
        "https://github.com/dwin-gharibi/ramzinex-mcp",
        "ramzinex-publicapi", notes="Unofficial connector evidence; verify with first-party docs before activation.",
    ),
    EndpointCandidate(
        "ramzinex.orderbook.sides", "ramzinex", "orderbook_snapshot", RoutePriority.P2,
        "https", "https://publicapi.ramzinex.com/exchange/api/v1.0/exchange/orderbooks/{pair_id}/buys + /sells",
        None, EvidenceLevel.COMMUNITY_ONLY,
        "https://github.com/dwin-gharibi/ramzinex-mcp",
        "ramzinex-publicapi", notes="Two requests; combine only when timestamps/consistency checks permit.",
    ),
    EndpointCandidate(
        "ramzinex.orderbook.all", "ramzinex", "orderbook_snapshot", RoutePriority.P3,
        "https", "https://publicapi.ramzinex.com/exchange/api/v1.0/exchange/orderbooks/buys_sells",
        None, EvidenceLevel.COMMUNITY_ONLY,
        "https://github.com/dwin-gharibi/ramzinex-mcp",
        "ramzinex-publicapi", notes="Bulk snapshot on same host; not an independent failure domain.",
    ),
)


def candidates_for(venue: str, capability: str) -> tuple[EndpointCandidate, ...]:
    return tuple(sorted(
        (
            candidate for candidate in ORDERBOOK_CANDIDATES
            if candidate.venue == venue and candidate.capability == capability
        ),
        key=lambda candidate: (candidate.priority.value, candidate.route_id),
    ))


def selectable_candidates(venue: str, capability: str) -> tuple[EndpointCandidate, ...]:
    return tuple(
        candidate for candidate in candidates_for(venue, capability)
        if candidate.selectable
    )
