# Risk management

The current local paper portfolio tracks manual simulated fills, inventory, cost basis, user-entered IRR fees, realized net outcomes and position ownership. Native TSETMC quotes must not mark an IRR portfolio until their scale is confirmed. Planned risk and observed execution risk are separate. A level touched in daily OHLC is insufficient evidence of an executable stop or target.

Before enabling sizing or actionable exits, configure risk per trade, portfolio risk, correlated exposure, simultaneous positions, daily loss and drawdown limits. Include spreads, taxes, queue priority, price limits, depth, suspensions, and partial or failed execution. Future stop and trailing-stop rules take priority over forecasts. A currency conversion must explicitly declare IRR or TOMAN and its source.
