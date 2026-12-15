---
name: trader-data
description: >-
  Market Data. The shared data layer under the other trader skills: reads
  bars from Alpaca's free market data API next to Yahoo Finance, checks them
  (valid, not stale), says where every number came from, and compares the two
  sources. Alpaca is read only and needs two keys in environment variables.
  The scanner, the entry timer, the exit planner, the Time Machine and the
  alerts use it, so Yahoo is no longer the only source. Use when the user
  says "use Alpaca data", "which data source is this", "compare Alpaca and
  Yahoo", "is my Alpaca key working", "check the data feed", "why do the
  volumes differ", "switch the data source", or before running any trader
  skill with a new data source.
argument-hint: "[check | bars SYMBOL | compare SYMBOL]"
---

# trader-data

Every trader skill needs prices. Until now they all asked Yahoo Finance, a
free but unofficial source that can lag, change or rate-limit you. This skill
adds Alpaca's market data as a second source and keeps one place that knows
how to talk to both. It reads data only. It cannot place an order, and it
never asks for, prints or stores a key.

`${CLAUDE_SKILL_DIR}` below is this skill's folder (where this SKILL.md lives).

```bash
python3 "${CLAUDE_SKILL_DIR}/marketdata.py" check                    # keys set? which feed? which source would run?
python3 "${CLAUDE_SKILL_DIR}/marketdata.py" check --ping             # one real request to Alpaca
python3 "${CLAUDE_SKILL_DIR}/marketdata.py" bars TSLA --interval 5m --range 1d
python3 "${CLAUDE_SKILL_DIR}/marketdata.py" bars TSLA --source yahoo
python3 "${CLAUDE_SKILL_DIR}/marketdata.py" compare TSLA --interval 5m --range 5d
python3 "${CLAUDE_SKILL_DIR}/marketdata.py" bars TSLA --offline alpaca-TSLA.json
```

Exit code 0 when it worked, 1 when it could not (the reason is one plain line).

## The two sources

| source | what it is | good | watch out |
| --- | --- | --- | --- |
| `alpaca` | Alpaca Market Data REST API, read only | An official, documented API with keys and limits you can see | The free plan is the IEX feed: one exchange, a fraction of the market's volume |
| `yahoo` | Yahoo Finance chart endpoints | No keys, consolidated volume | Unofficial: it can lag, change or answer 429 |

`--source auto` (the default) uses Alpaca when the keys are set and Alpaca
answers, and Yahoo otherwise. When Alpaca fails and Yahoo takes over, the
output says so. `--source alpaca` never falls back: it is an error instead.
`--source yahoo` is what the pack did before. Every skill that reads prices
takes the same `--source` flag.

## Keys

Two environment variables, set by the user outside the chat:

```
ALPACA_API_KEY      ALPACA_SECRET_KEY
```

(`APCA_API_KEY_ID` and `APCA_API_SECRET_KEY`, Alpaca's own names, also work.)
Use the paper account's keys. They are the same ones the Alpaca MCP server
uses in `trader-broker`, but the MCP server reads them from Claude Desktop's
config file and this tool reads them from the environment, so the user sets
them in both places. Never paste a key into the chat, a file in the project or
a commit. If the user pastes one, tell them to delete the message and make new
keys in the Alpaca dashboard.

## What it reads and writes

| file | what |
| --- | --- |
| `trader/config.json` | read: the `data` block below. Nothing is written |

```json
"data": {
  "source": "auto",
  "alpaca_feed": "iex",
  "stale_after_intervals": 2,
  "compare_warn_pct": 0.5,
  "regular_only": true
}
```

`alpaca_feed` is `iex` (free) or `sip` (all exchanges; recent SIP data needs a
paid Alpaca plan). The tool never switches feed on its own: if Alpaca refuses
`sip`, the user gets an error and decides. `regular_only` keeps the 9:30 to
16:00 New York bars, like Yahoo's default.

## What it checks

Every series gets a status, with the reason:

- **INVALID**: a price missing or not positive, a high below the low, an open
  or close outside the high-low range, negative volume, timestamps out of
  order or off the interval's grid, or no bars at all. An INVALID series is
  never used to decide an entry.
- **STALE**: during the regular session, the last bar is older than
  `stale_after_intervals` intervals, or there is no bar yet today. A STALE
  series is fine for history but must not trigger an entry or an alert.
- **OK**: neither.

## Compare

`compare` lines up the closes of Alpaca and Yahoo for the same symbol, interval
and bars, and reports how many bars each has, the mean and largest difference,
and a warning above `compare_warn_pct`. It is for looking, not for choosing:
the skills still use the one source you picked.

IEX is a single exchange. Its volume is a small share of the consolidated
volume Yahoo shows, and its prices can differ by a few cents. A volume filter
that passes a stock on Yahoo can fail it on IEX. That is expected, not an
error. If it matters, say so to the user and offer `sip`.

## Steps

1. `marketdata.py check`. If the keys are not set, explain the two variables
   and that Yahoo keeps working meanwhile. Do not ask for the keys.
2. `marketdata.py check --ping` to confirm the keys and the feed work.
3. `marketdata.py compare TSLA` once, so the user sees how the two sources differ
   on a stock they know.
4. Run the other skills as usual. They print which source they used.

## What it never does

- Never places an order, and has no code that can.
- Never asks for, reads aloud, stores or repeats a key or a secret.
- Never switches from `sip` to `iex` (or the other way) without the user.
- Never fills in or invents a bar when a source has none.
- Never presents IEX and SIP as the same data.

## Safety

- Education and tooling, not financial advice. Data on a screen is not a
  prediction, and a free feed can be late or incomplete.
- Check anything that matters against your broker before you act on it.
- Nothing in this pack places an order except trader-broker, and only after
  trader-risk passed that exact order today and the user typed an explicit yes.
