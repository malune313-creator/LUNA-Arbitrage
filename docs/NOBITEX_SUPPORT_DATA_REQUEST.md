# Nobitex Support — Request for Spot Market Trading Constraints and Fee Rules

Subject: Request for official Spot API market rules and fee details for BTCIRT and BTCUSDT

Hello Nobitex Support Team,

We are developing a read-only market-data and paper-trading research system for Nobitex Spot. No live order will be submitted as part of this inquiry.

Please provide written confirmation of the current trading constraints for the following Spot markets:

- BTCIRT
- BTCUSDT

For each market, please confirm:

1. **Price tick size:** the exact minimum price increment accepted by the matching engine.
2. **Quantity step size:** the exact minimum quantity increment accepted for the base asset.
3. **Minimum base quantity:** the smallest BTC quantity accepted, if a separate minimum exists.
4. **Minimum order notional:** the minimum total order value and its quote currency.
5. **Precision vs. increment:** whether the `pricePrecisions` and `amountPrecisions` fields returned by `GET /v2/options` represent display/decimal precision only, or the actual enforced tick size and quantity step.
6. **Fee schedule:** current Spot maker and taker fee rates for BTCIRT and BTCUSDT, including all applicable user tiers.
7. **Fee tier calculation:** the volume measurement window, recalculation frequency, and how a user's current tier is determined.
8. **Fee deduction currency:** for buy and sell trades in each market, which asset is charged the trading fee? Does this differ by market or fee tier?
9. **API rate limits:** current public REST limits for `/v3/orderbook/{symbol}`, `/v3/orderbook/all`, `/v2/trades/{symbol}`, `/market/stats`, and public WebSocket subscriptions.
10. **WebSocket order-book contract:** whether the non-Fossil `public:orderbook-{symbol}` publication is a complete snapshot or a delta, and what supported procedure should be used to detect gaps and resynchronize after reconnect.

If possible, please point us to the authoritative documentation or provide a sample response/schema with sensitive information removed.

We specifically need the exact tick size, quantity step, minimum base quantity, minimum notional, and applicable maker/taker fee rules. We will not infer these values from decimal precision alone.

Thank you.
