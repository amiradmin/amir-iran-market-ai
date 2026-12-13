# Data sources

Phase 1.1 serves configured ticker labels and system health. Collection begins after source verification.

| Candidate | Intended observations | Status |
| --- | --- | --- |
| TSETMC instrument lookup or market watch endpoints | Stable instrument identifier, ticker, and market board | Unverified candidate |
| TSETMC trade and price history endpoints | Last price, closing price, cumulative volume, and trading session | Unverified candidate |
| TSETMC client-type endpoints | Individual buyer and seller counts, volumes, and traded values where available | Unverified candidate |
| Domestic gold quote provider | Comparable price series for a specific domestic gold instrument and denomination | Provider selection pending |

Before enabling a source, verify access terms, schemas, identifiers, denominators, timestamp semantics, publication delays, correction behavior, and currency. Record the source name and endpoint, raw instrument identifier, original timestamp and timezone, normalized UTC timestamp, retrieval time, first known availability time, and raw payload reference. Preserve late arrivals and revisions so historical reconstruction can use only records available at each decision time.

Record whether each monetary field is IRR, toman, or another denomination before conversion. Use IRR for normalized calculations and document conversions. Preserve the quoting unit for gold and the volume unit for every instrument. Keep synthetic fixtures out of any live-data path.
