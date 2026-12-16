# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A Claude Code plugin / skill pack ("Trader skill v2", MIT) of 12 skills: 11 day-trading skills plus `trader-data`, the shared market-data layer (Alpaca next to Yahoo). Each skill is a top-level folder `trader-*/` holding a `SKILL.md` (frontmatter + instructions that Claude follows) and, usually, one standard-library Python script that does the work. `.claude-plugin/plugin.json` declares `"skills": "./"`, so the folders at the repo root are the skills; there is no build step and no dependencies (Python 3.8+, stdlib only).

`spec/Especificacion_Funcional_Day_Trader_Skill_V2.md` (untracked, in Spanish) is a functional spec for a planned "Multi-Source Data Intelligence V2 with Alpaca" evolution; it describes intended work, not current code.

## Commands

```bash
python -m unittest discover -s tests -v                    # whole suite (offline, uses fixtures)
python -m unittest discover -s tests -p "test_risk.py" -v  # one test file
python -m unittest discover -s tests -k test_name          # one test by name
python trader-risk/check.py --now "2026-10-19 10:15" --no-write   # run a tool directly
```

Tests locate the repo through `tests/_load.py`, so cwd does not matter for locating scripts.

## Architecture

**Pipeline through files.** Skills do not call each other; they hand off through JSON files in a `trader/` folder in the *user's* project (not this repo):

```
scanner -> news -> entry -> exit -> timemachine -> budget -> risk -> broker   (one trade)
alerts (while open);  news / analyst / pelosi (on a schedule)
```

`watchlist.json` (scanner) -> `plan.json` (exit) -> `orders.json` (budget) -> `state/risk.json` (risk verdicts) -> `state/broker.json` (broker log). `trader/config.json` holds user limits (paper flag, max loss, `no_entries_after`, `sec_user_agent`). When changing a script's output format, check the SKILL.md of every downstream skill and its tests.

**SKILL.md and script are a pair.** The SKILL.md documents CLI flags, files read/written, and the behavior Claude must follow; `${CLAUDE_SKILL_DIR}` in it points at the skill's folder. Keep the two in sync. `tests/test_repo.py` enforces repo-wide invariants: exactly the 12 skill folders (and the exact set of root entries, so a new root file or folder must be added to that list), frontmatter shape, the repo "about" string matching plugin.json/README, the safety block present in skills on the order path (`ORDER_PATH`), and no v1-only skills (`V1_ONLY`).

**Safety model is a core invariant.** Nothing may place an order on its own: only `trader-broker` can lead to an order, only after `trader-risk` PASSes that exact order *today* and the user types yes; paper trading is the default. Exits must always be possible (risk checks exits for format/asset/short only; other rules become warnings). Don't weaken these when editing.

**Scripts** read free public data (Yahoo chart endpoints, Nasdaq Trader SymDir, SEC EDGAR, House Clerk) with no API keys. Most accept `--now "YYYY-MM-DD HH:MM"` (New York time) to pin the clock, `--offline PATH`/fixtures to avoid the network, `--json`, and `--no-write`. All market times are US/Eastern.

**Data layer (`trader-data/marketdata.py`).** Alpaca market data (read only, keys from `ALPACA_API_KEY`/`ALPACA_SECRET_KEY` env vars, never files or chat) sits next to Yahoo. Skills keep their own Yahoo download code and error classes; the migrated ones (entry, exit, timemachine, alerts, news, scanner) load the module with a small `_marketdata()` bootstrap that finds the sibling `trader-data/` folder (None means Yahoo only) and call `md.fetch_chart_text(...)`, which returns a Yahoo-v8-shaped chart even for Alpaca, so each script's parser and logic stay untouched. `--source auto|alpaca|yahoo`: auto falls back to Yahoo with a stderr note starting "Alpaca failed"; `alpaca` never falls back; the feed (iex/sip) is never switched silently. Results record `source`/`feed`. STALE or INVALID series must not trigger entries or alerts. Scanner and alerts/news differ from the chart-text pattern: the scanner builds its own series from `md.alpaca_bars` in batches (no stage 2 with Alpaca; iex volume floor scaled by `IEX_VOLUME_SHARE`, 2.5%, a deliberately low cut: measured iex median is 4.2% of consolidated daily volume), alerts and news use `fetch_chart_text` per ticker. Alerts keeps Stooq as a third source. **Brokers.** `"broker": "alpaca"|"ibkr"` in config. Orders stay Alpaca-shaped internally; `ticket.py` renders them per broker (Alpaca: the `place_stock_order` JSON; IBKR: plain-English drafts for the connector, which only drafts and has no cancel tool; bracket is three separate drafts unless config `ibkr.bracket` is true). The broker is in the fingerprint for non-Alpaca (Alpaca fingerprints are unchanged) and in `risk.json`, so switching broker invalidates PASSes. The IBKR tool names come from the connector listing and are untested with a real account (spec: `spec/Especificacion_Mejora_Multi_Fuente_Multi_Broker.md`).

## Tests

On this Windows machine `PYTHONHOME` points at a broken Python 3.11 (ZKBioTime), so plain `python -m unittest` dies with "SRE module mismatch". Run the suite as `<python 3.14 path> -I -m unittest discover -s tests` (`-I` ignores `PYTHON*` env vars).

`tests/test_<skill>.py` per skill; `tests/_load.py:load(folder, name)` imports a script by path because folder names contain hyphens (`load("trader-risk", "check")`). Fixtures in `tests/fixtures/<skill>/` are cut from real data (TSLA 5-minute bars for the 60 days to 2026-10-19, the 10:15 ORB scan, etc.) and the tests reproduce the numbers in the README's worked TSLA example, so changing algorithms usually means updating those expected numbers deliberately. Tests never hit the network.
