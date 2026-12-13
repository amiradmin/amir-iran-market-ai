# Backtesting

The existing chronological paper-outcome command reports prospectively recorded manual exercises by frozen strategy version. Its output is research evidence. There is no validated historical simulator or activation gate fed by that report.

A future chronological simulator must select only the source versions known at decision time, use an instrument calendar and verified corporate actions, and prohibit same-candle execution from a signal computed at that candle’s close. Model next-session gaps, fees and taxes, spreads, slippage, queue and limit restrictions, suspensions, partial fills and failed execution. Preserve delisted instruments and historical universe membership.

Freeze candidate parameters before each holdout. Compare each strategy independently with cash, buy and hold, simple momentum, moving average and an instrument-appropriate benchmark. Report net performance, drawdown, risk-adjusted and per-trade metrics, holding period and execution rate by instrument, regime, and horizon.
