Alpaca fixtures for trader-data.

These two files are real captures from Alpaca's market data API (GET /v2/stocks/bars,
feed iex, timeframe 5Min, adjustment raw): TSLA's 5-minute bars of 2026-10-19 from 09:30
to 10:45 New York time (16 bars), kept exactly as Alpaca returned them (t, o, h, l, c, v,
n, vw), captured on 2026-12-16 with a paper account's keys. Only the window and the
wrapper differ: alpaca-TSLA is the single-symbol shape, alpaca-multi the multi-symbol one.

Against Yahoo's consolidated bars of the same day (tests/fixtures/trader-entry), the closes
differ by 0.04 % on average and 0.25 % at most, and IEX volume is about 1.2 % of Yahoo's
(IEX is one exchange). The tests state those differences instead of expecting equality.

The other Alpaca-shaped data in tests/test_data.py (alerts, news, scanner, the 60-day
timemachine file) is still built from Yahoo fixtures, not captured.
