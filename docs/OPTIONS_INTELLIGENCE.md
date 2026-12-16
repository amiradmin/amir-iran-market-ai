# Options Intelligence — phase 1
Primary goal: evidence-based manual options swing trading via EasyTrader. No automated execution.
The new dashboard section persists selected underlying symbols, option type and polling interval in browser storage. The existing watchlist supplies candidate underlyings; inclusion does not imply active options.
GET /api/options/scan?symbol=توان&type=both uses the cached TSETMC market-watch collector. It matches explicit Persian option names and exact underlying tokens only. These are unverified candidates, not an options chain. Trade count is an observation, not an opportunity score. Polling is browser-only; the upstream cache refreshes at 60 seconds. Missing results do not prove absence of options. No strike, expiry, order book, Greeks, ranking or recommendations are inferred.
Next: verify a dedicated options feed and instrument IDs, expiry and strike units, executable quotes and timestamps; persist versioned observations and test chronological strategies with fees and liquidity constraints. Only then enable decision outputs.
Checks: python -m django test backend.tests_options --settings=backend.settings ; frontend npm run build.
