Alpaca fixtures for trader-data.

These two files are real captures from Alpaca's market data API (GET /v2/stocks/bars,
feed iex, timeframe 5Min, adjustment raw): TSLA's 5-minute bars of 2026-10-19 from 09:30
to 10:45 New York time (16 bars), kept exactly as Alpaca returned them (t, o, h, l, c, v,
n, vw), captured on 2026-12-16 with a paper account's keys. Only the window and the
wrapper differ: alpaca-TSLA is the single-symbol shape, alpaca-multi the multi-symbol one.

Against Yahoo's consolidated bars of the same day (tests/fixtures/trader-entry), the closes
differ by 0.04 % on average and 0.25 % at most, and IEX volume is about 1.2 % of Yahoo's
(IEX is one exchange). The tests state those differences instead of expecting equality.

The scanner has its own real captures (tests/fixtures/trader-scanner/README-alpaca.md). The
Alpaca-shaped 60-day timemachine file in tests/test_data.py is still built from a Yahoo
fixture, not captured.

alpaca-quotes-2026-10-19.json is also a real capture (feed iex, adjustment raw, taken on
2026-12-16): {"5Min": {...}, "1Day": {...}}, each an Alpaca multi-symbol bars answer for TSLA,
AAPL, AXP, BAC, GOOGL and KO. 5Min is 2026-10-19 from 09:30 to 10:45 New York time (16 bars
each), 1Day is 2026-10-05 to 2026-10-16. tests/test_data.py serves it as Alpaca's answer for the
alerts and news tests. Its TSLA 5-minute bars are the same as alpaca-TSLA-2026-10-19-5m.json.
IEX's daily close is the last trade on IEX, not the official close: TSLA's 2026-10-16 close is
354.65 here and 354.72 at Yahoo.
