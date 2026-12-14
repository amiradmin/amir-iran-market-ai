# Data sources

The dashboard reads historical TSETMC daily data when the page loads. The request retrieves five recent rows per verified instrument and displays the newest dated row with positive trading activity before the current Tehran calendar day. The current calendar day is excluded even after trading ends. No background collection or storage is involved.

The dashboard displays traded quantity (`qTotTran5J`) and number of trades (`zTotTran`). Quantity is in shares for خودرو and fund units for عیار, اطلس, آوند, and توان. The monetary fields are omitted while their currency scale remains provisional. The session date comes from `dEven`, and the source clock comes from `hEven`. The latter is formatted as a clock without assigning a source timezone or claiming it is a publication time. The separate UTC retrieval timestamp records when the copy was received. Missing or invalid source clocks are labeled unknown, and unavailable instruments are shown without placeholder values.

## Watchlist identity

Each symbol had one exact match in the TSETMC instrument search after trimming whitespace and normalizing Arabic yeh and kaf for matching. A separate instrument detail request confirmed each code, source ticker, and identity field. The [instrument reference](../config/tsetmc_instruments.json) preserves the raw ticker, provider flow code, source URL, retrieval time in UTC, and SHA-256 of the response body. The hashes identify the bytes observed during verification. Raw response bodies are excluded from this repository.

| Watchlist symbol | TSETMC `insCode` | Source `cIsin` | Source `instrumentID` | Source `flow` |
| --- | --- | --- | --- | --- |
| عیار | 34144395039913458 | IRTKMOFD0006 | IRTKMOFD0001 | 7 |
| اطلس | 11427939669935844 | IRT3SATF0007 | IRT3SATF0001 | 2 |
| آوند | 31039212000825988 | IRT3AVNF0008 | IRT3AVNF0001 | 2 |
| خودرو | 65883838195688438 | IRO1IKCO0008 | IRO1IKCO0001 | 1 |
| توان | 41927452991671109 | IRT3TVAF0002 | IRT3TVAF0001 | 2 |

Store `insCode` as a decimal string to preserve precision across JSON and JavaScript. Keep the two alphanumeric identity fields separate. Use the exact symbol and distinguish the ordinary instrument from similarly named instruments, derivatives, and other trading variants. In spot checks for عیار and خودرو, `GetInstrumentIdentity/{insCode}` returned matching labels and alphanumeric identifiers but returned `insCode: "0"` and `flow: 0`. Use `GetInstrumentInfo` for the code and flow. A point-in-time mapping of symbol changes and instrument replacements is still needed for historical replay.

## Endpoint verification

The routes below use HTTPS GET requests against [TSETMC’s JSON host](https://cdn.tsetmc.com). The verification date was 2026-12-13 in Tehran. Replace `{symbol}` with the URL-encoded Persian ticker and `{insCode}` with the exact decimal string. Search outputs use `instrumentSearch`; instrument details use `instrumentInfo`.

```sh
curl -fsS --max-time 15 -A 'Mozilla/5.0' \
  'https://cdn.tsetmc.com/api/Instrument/GetInstrumentInfo/34144395039913458'
```

An HTTP 200 counts as a usable result only when the expected JSON envelope and relevant fields are present. HTML, empty records, and transient transport errors need their own handling. A response observed in one environment establishes reachability for that request and time.

| GET route under `/api` | Observed result |
| --- | --- |
| `/Instrument/GetInstrumentSearch/{symbol}` | HTTP 200 with one exact ticker match across each of the five queries. |
| `/Instrument/GetInstrumentInfo/{insCode}` | HTTP 200 with matching identity and flow for all five. |
| `/ClosingPrice/GetMarketWatch` | HTTP 200 with 3,069 `marketwatch` rows, both with and without the full watch query. An earlier request returned HTTP 403. The query used `market=0`, `paperTypes[0]` through `paperTypes[8]` set to 1 through 9, `withBestLimits=false`, `hEven=0`, and `RefID=0`. |
| `/ClosingPrice/GetClosingPriceDailyList/{insCode}/5` | HTTP 200 with five rows per ticker. Each returned a traded session dated 2026-12-12. |
| `/ClosingPrice/GetClosingPriceDaily/{insCode}/20261212` | HTTP 200 with a nonempty `closingPriceDaily` object for all five. |
| `/ClosingPrice/GetClosingPriceInfo/{insCode}` | HTTP 200 with a nonempty `closingPriceInfo` object for all five across the initial probe and retries. Four symbols initially returned HTTP 502 or 500. |
| `/ClosingPrice/GetClosingPriceHistory/{insCode}/20261212` | HTTP 200 across the initial probe and retries. Returned 3,216 rows for اطلس and one row each for the other four. عیار initially returned HTTP 502 and توان timed out. Completeness is unverified. |
| `/Trade/GetTradeHistory/{insCode}/20261212/false` | HTTP 200 with nonempty `tradeHistory` for all five. Cancellation and duplicate handling remain unverified. |
| `/ClientType/GetClientType/{insCode}/1/0` | HTTP 200 with a nonempty `clientType` object for all five. The sampled objects exposed no source date or time. Freshness and exact parameter semantics remain unverified. |
| `/ClientType/GetClientTypeHistory/{insCode}` | HTTP 200 with nonempty history arrays for all five, with `recDate` on sampled rows. |
| `/ClientType/GetClientTypeHistory/{insCode}/20261212` | HTTP 200 with a `clientType` object dated 2026-12-12 for all five. Individual plus legal totals on each side matched the same session's daily volume and traded value for every ticker. |

The legacy market-watch feed returned HTTP 403, and the legacy Excel route timed out. The alternate CDN hostname failed DNS resolution in this environment. These alternatives remain unverified. Review permitted usage, redistribution terms, and rate limits before enabling a collector.

## Timestamps and units

| Fields | Interpretation and handling |
| --- | --- |
| `dEven`, `recDate` | Preserve the raw integer. For tested historical data, interpret valid date values as a Gregorian session date in `YYYYMMDD`. Validate against the requested date when present. Metadata flags such as search `lastDate` require separate interpretation. |
| `hEven`, `lastHEven`, `finalLastDate` | Preserve the endpoint-specific fields. Read valid `hEven` values as zero-padded `HHMMSS` only when the endpoint has an established clock and event meaning. Date-only records keep date precision. Leave normalized event UTC unset where the source timezone, field meaning, or time precision is unresolved. |
| `pClosing`, `pDrCotVal`, `pTran` | Closing, last-traded, and trade prices. The provisional unit is IRR per share for خودرو and IRR per traded fund unit for the other four. |
| `qTotTran5J`, `qTitTran`, client-type volume fields | Cumulative session quantity, individual trade quantity, and quantity per client type, respectively. Measure in shares for خودرو and fund units for the four funds. Preserve the source numbers and avoid rounding. |
| `qTotCap`, client-type value fields | Session traded value and aggregate traded value by client type. The provisional unit is total IRR. Historical totals can establish agreement between endpoints in their raw scale, while a provider currency label or reconciliation to an explicitly denominated record is needed to establish that scale. |
| `zTotTran`, client-type count fields | Trade count and client-type counts. Keep them separate. The provider's distinct-participant and aggregation rules still need verification. |

The historical trade and intraday price samples included rows with `dEven: 0`, even when the request specified a valid session date. Preserve the request's date and the raw row date separately. Daily rows for 2026-12-12 also showed different `hEven` values across instruments, including `122958` for اطلس and `180000` for عیار. These values alone cannot establish publication time. The market-watch sample also included a row with `dEven: 0`.

The JSON samples do not carry a timezone offset or a currency label for these fields. The [TSETMC frontend bundle](https://www.tsetmc.com/main.bf1656717c15f6ea0e18.js) uses Tehran timezone for some UI displays and labels some derivatives fields in rial. Those UI labels do not establish the units or clock semantics of the watchlist endpoints. `Asia/Tehran` is the candidate market timezone. Verify it and establish each field's meaning before converting event times to UTC. The project normalizes money to IRR once the source denomination is verified. Record any conversion explicitly, including a factor of 10 for values verified as toman. The domestic gold return baseline still needs a provider and a consistent quote denomination and unit.

## Provenance and availability

Store the provider, exact request URL and parameters, endpoint and schema version when available, raw instrument ID and ticker, raw date and time fields, timezone and its evidence, normalized UTC when justified, actual UTC retrieval time, HTTP status and cache headers, response hash, and a raw payload reference. Treat rejected, empty, stale, and malformed responses as separate outcomes.

Track first observed availability separately from event and retrieval time. An HTTP `Date` header identifies a response timestamp and can reflect caching. A historical download proves that the record was observable when retrieved. Preserve versions and late arrivals, and use only values known by the decision time in backtests. Keep explicitly labeled synthetic fixtures separate from source evidence.

## Historical OHLCV collection

The 30-row variant of `GetClosingPriceDailyList/{insCode}/30` returned HTTP 200 and 30 raw rows per watchlist symbol during verification. The collector accepts only matching instrument codes, valid session dates before the current Tehran calendar day, positive trading volume and count, and coherent positive OHLC values. It excludes duplicate dates. Retained rows can therefore be fewer than 30.

Daily open, high, low, and close use `priceFirst`, `priceMax`, `priceMin`, and `pClosing`. The last trade field `pDrCotVal` is separate from the provider closing price. Volume uses `qTotTran5J`. The source's `priceYesterday` is stored as a comparison reference, with currency scale still unverified. Storage retains the native quote, endpoint URL, response digest, raw `dEven` and `hEven`, and UTC retrieval timestamp. Raw response bodies are not stored.

## Phase 1.3 instrument classifications

On December 13, 2026, direct TSETMC Identity requests were matched to all five configured instrument codes. The issuer pages independently establish the fund subtypes. Classifications refer to the current instrument identity and must not be retroactively assumed across all historical dates.

| Symbol | Verified classification | Evidence |
| --- | --- | --- |
| عیار | Gold ETF | [Mofid Ayar](https://www.emofid.com/funds/ayar/) |
| اطلس | Equity ETF | [Mofid Atlas](https://www.emofid.com/funds/atlas/) |
| آوند | Fixed-income ETF | [Mofid Avand](https://www.emofid.com/funds/avand/) |
| خودرو | Iran Khodro equity | [TSETMC instrument identity](https://cdn.tsetmc.com/api/Instrument/GetInstrumentInfo/65883838195688438) |
| توان | Leveraged ETF, tradeable premium unit | [Mofid Tavan](https://www.emofid.com/funds/tavan-leveraged/) |

## Extended short-term history

Direct verification in the development environment confirmed the `GetClosingPriceDailyList/{insCode}/120` route for all five configured instruments. In the first local collection the validator retained 116 rows for عیار, 120 for اطلس, 120 for آوند, 115 for خودرو, and 120 for توان. Existing 30-row snapshots were preserved. Additional coverage is granted only for rows that pass the existing identity, date, activity, and OHLC validation. The feature layer further truncates its warmup window at the first missing or mismatched previous-close reference when walking backwards.

No complete session calendar, timestamped executable quotes, or genuine intraday bar feed is verified. Dates with no retained observation do not establish a holiday or suspension. Prices remain in the native source scale until IRR or TOMAN denomination is confirmed.

## Market-wide watch

The expandable Market Data panel reads the market-wide TSETMC `GetMarketWatch` response without paper-type restrictions. Scope means all unique named instrument IDs in this response, including derivative listings. It does not establish a complete exchange register or an eligible trading universe.

The market-wide response uses `lva` and `lvc` for names, `pdv` and `pcl` for last and closing prices, `py` for the provider's previous price reference, and `qtj` and `ztt` for volume and trade count. Sample responses returned valid compact fields alongside zero-valued long-form fields. Relative change uses last price divided by the positive reference minus one. For rows without reported trades, price and change are omitted. We preserve provider instrument IDs as strings and display raw quote scale and instrument-native quantity. The observed response supplied zero dates, so no market session date is inferred.

The proxy shares an in-memory snapshot for 60 seconds. It labels a failed refresh with retained data as stale for up to 15 minutes. The retrieval clock and response digest describe the fetched payload. Retrieval does not verify each quote's freshness or execution feasibility. This feed is for monitoring, and the decision engine still uses its separately verified universe and historical inputs.

## Market-wide opportunity research

The scanner admits the individually verified instrument IDs and ordinary-share identities from the market-watch groups `(flow=1, yVal=300, IRO1…0001)` and `(flow=2, yVal=303, IRO3…0001)`. The identity suffix excludes observed block variants. Other groups and funds without a verified subtype remain outside this research universe. These rules select instruments for research, with execution eligibility checked separately.

The collection command defaults to 45 recent observed dates and reuses previously verified dates from the bulk `GetInstrmentsHistoryInDay` endpoint. Each accepted response must contain at least one instrument whose OHLC and activity match the same-date independent per-instrument snapshot. This corroborates the request date even when the response row supplies `dEven: 0`. The original date and clock remain recorded. The market scanner uses these dated snapshots without per-symbol network calls. It reports absent latest-session records, missing comparison windows, reference discontinuity, and unverified entry and execution checks. The existing individually collected histories remain available.


Trend analysis requires 21 valid traded sessions with a continuous previous-close reference in the latest window. The scanner reports validated row count and continuous reference count separately. A gap in reference continuity suppresses the trend even when the row count reaches 21. The coverage chart reports instruments with valid rows per collected date. It does not imply exchange-calendar completeness.

An optional top-up asks the verified per-instrument daily endpoint for ordinary equities with fewer than 21 bulk rows. A usable longer history is stored separately with its own provenance. The scanner selects one history for the instrument, preserving the original bulk snapshots and retaining insufficiency when the source still supplies fewer than 21 rows.
