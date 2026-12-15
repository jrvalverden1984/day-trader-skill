Alpaca-shaped fixtures for trader-data.

These files are NOT captures from Alpaca. They are TSLA's 5-minute bars of
2026-10-19 (tests/fixtures/trader-entry/TSLA-2026-10-19-5m.json, real Yahoo
data), re-written mechanically in Alpaca's documented bars response shape
(t, o, h, l, c, v, n, vw), prices rounded to cents, the live off-grid tick
dropped. n and vw are filler. They prove the conversion and the checks; they
say nothing about how Alpaca's IEX feed differs from Yahoo.

Replace them with real captures once an Alpaca paper account exists.
