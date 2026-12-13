# Short-term trading strategies

Swing research targets one to five sessions. An extended five-to-ten-session family needs a separate evaluation. Intraday research requires verified trade sequence, timeframes, session boundaries, and execution evidence.

The six Phase 1.3 rules and their exact conditions remain defined in [Architecture](ARCHITECTURE.md). Trend Pullback and Risk-Based Exit are preliminary research rules. Breakout Confirmation does not yet verify a retest. Volume Confirmation does not establish money flow. Gold Fund Valuation remains gated by synchronized NAV, gold, and FX evidence. No rule is validated for recommendations.

| Requested rule | Next validation requirement |
| --- | --- |
| TREND_PULLBACK | Freeze trend, correction, rebound, and maximum extension rules |
| BREAKOUT_RETEST | Verify a level, later retest, and false-breakout criteria with executable timing |
| RANGE_EDGE_BOUNCE | Test support, rebound and resistance exit inside verified sideways regimes |
| MOMENTUM_CONTINUATION | Verify distinct acceleration, relative volume and exhaustion conditions |
| VOLATILITY_COMPRESSION_EXPANSION | Freeze compression and breakout definitions before holdout testing |
| FAILED_BREAKOUT_REVERSAL | Establish ordered breach, recovery and confirmation evidence |
| MONEY_FLOW_MOMENTUM | Verify individual buyer and seller counts, monetary scale, flow timestamps and price confirmation |
| GOLD_FUND_SHORT_TERM | Synchronize verified NAV, fund quotes, domestic gold, global gold and FX |
| RISK_BASED_EXIT | Record position risk limits and verify timestamped bids, restrictions and fill assumptions |

Technical features are observations. Daily ATR is Wilder-smoothed true range divided by close. RSI uses Wilder gains and losses. EMA distance is the close relative to a 20-session EMA. MACD uses 12/26 EMAs and a nine-session signal EMA, with its histogram normalized by close. ADX uses 14-session Wilder smoothing. Bollinger position places the close between 20-session mean bands at two population standard deviations. Insufficient warmup, undefined ratios, and reference discontinuities restrict what is shown. These observations do not set prices, stops, targets, or trading direction.
