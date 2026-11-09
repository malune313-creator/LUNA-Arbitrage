"""Deterministic two-venue spot arbitrage profitability calculation.

This is an estimate, not an execution guarantee. It deliberately excludes
withdrawal/transfer latency and market impact beyond supplied depth levels.
All inputs are decimal strings; no binary floating-point arithmetic is used.
"""
from decimal import Decimal, InvalidOperation


def D(value, name):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"{name} must be a decimal") from exc
    if not result.is_finite():
        raise ValueError(f"{name} must be finite")
    return result


def estimate_arbitrage(buy_asks, sell_bids, quantity, buy_fee_rate="0", sell_fee_rate="0"):
    """Match ask/bid depth and return gross/net quote PnL for a requested base quantity."""
    remaining = D(quantity, "quantity")
    buy_fee, sell_fee = D(buy_fee_rate, "buy_fee_rate"), D(sell_fee_rate, "sell_fee_rate")
    if remaining <= 0 or not (0 <= buy_fee < 1) or not (0 <= sell_fee < 1):
        raise ValueError("quantity must be positive and fee rates must be in [0, 1)")
    def levels(items, label):
        out=[]
        for price, size in items:
            p, q = D(price, label+".price"), D(size, label+".quantity")
            if p <= 0 or q <= 0: raise ValueError(f"{label} levels must be positive")
            out.append((p,q))
        return out
    asks=levels(buy_asks,"ask"); bids=levels(sell_bids,"bid")
    buy_cost=Decimal(0); sell_proceeds=Decimal(0); filled=Decimal(0)
    ai=bi=0
    while remaining > 0 and ai < len(asks) and bi < len(bids):
        ap, aq=asks[ai]; bp, bq=bids[bi]
        if bp <= ap: break
        take=min(remaining,aq,bq)
        buy_cost += take*ap
        sell_proceeds += take*bp
        remaining -= take; filled += take
        asks[ai]=(ap,aq-take); bids[bi]=(bp,bq-take)
        if asks[ai][1] == 0: ai += 1
        if bids[bi][1] == 0: bi += 1
    buy_fee_quote=buy_cost*buy_fee
    sell_fee_quote=sell_proceeds*sell_fee
    net=sell_proceeds-sell_fee_quote-buy_cost-buy_fee_quote
    return {
      "requested_quantity":str(D(quantity,"quantity")),"filled_quantity":str(filled),
      "unfilled_quantity":str(remaining),"buy_cost_quote":str(buy_cost),
      "sell_proceeds_quote":str(sell_proceeds),"buy_fee_quote":str(buy_fee_quote),
      "sell_fee_quote":str(sell_fee_quote),"gross_pnl_quote":str(sell_proceeds-buy_cost),
      "net_pnl_quote":str(net),"net_return_on_cost":str(net/buy_cost if buy_cost else Decimal(0)),
      "depth_complete":remaining==0,"profitable_before_transfer_costs":remaining==0 and net>0
    }
