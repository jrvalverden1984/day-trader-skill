Real Alpaca captures for trader-scanner.

alpaca-wall5m-2026-10-19.json.gz and alpaca-daily-2026-10-19.json.gz are answers of Alpaca's
market data API (GET /v2/stocks/bars, feed iex, adjustment raw), merged per symbol as
{"bars": {SYM: [...]}} with the rows exactly as returned (t, o, h, l, c, v, n, vw). They were
captured on 2026-12-16 with a paper account's keys for the same 234 symbols as the Yahoo bundle
wall5m-2026-10-19.json.gz:

- alpaca-wall5m: 5-minute bars of 2026-10-19 from 09:30 to 10:20 New York time. 231 symbols
  have bars (3 have none on IEX); 222 of them have all of the 10 bars.
- alpaca-daily: daily bars from 2026-08-17 to 2026-10-16 for 233 symbols (median 44 bars).

IEX is one exchange, so thin stocks miss 5-minute bars and are dropped as unusable: the opening
range breakout scan keeps 214 of 231 charts here, where Yahoo's bundle keeps 231. The tests in
tests/test_data.py state those numbers.
