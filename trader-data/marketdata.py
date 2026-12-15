#!/usr/bin/env python3
"""Market data for the day-trader skills: Alpaca next to Yahoo. Standard library only.

The other skills ask this module for bars instead of calling a data vendor
themselves. It speaks to Alpaca's market data REST API (read only) and turns
what comes back into the shape the skills already read, the Yahoo "chart v8"
shape, so a skill changes only where it downloads.

    python3 marketdata.py check [--ping]                   # keys found? feed? (never prints a key)
    python3 marketdata.py bars TSLA --interval 5m --range 1d [--source auto|alpaca|yahoo] [--json]
    python3 marketdata.py compare TSLA --interval 5m --range 5d      # Alpaca against Yahoo
    python3 marketdata.py compare TSLA --alpaca-file A.json --yahoo-file Y.json      # offline

Sources:
  auto    Alpaca when the keys are set and it answers, else Yahoo, and it says so
  alpaca  Alpaca only: an error when it cannot answer
  yahoo   Yahoo only (what the pack did before)

Keys: environment variables ALPACA_API_KEY and ALPACA_SECRET_KEY (APCA_API_KEY_ID
and APCA_API_SECRET_KEY work too). Never in a file, never printed.

Feed: "iex" (free, one exchange) or "sip" (all exchanges, needs a paid plan for
recent data). It is set in trader/config.json, "data": {"alpaca_feed": "iex"}.
This module never switches feed by itself: a refused feed is an error.

Every series says where it came from: source, feed, status (OK, STALE, INVALID).
IEX is one exchange, so its volume is a fraction of the whole market's and its
prices can differ a little from Yahoo's consolidated ones. That is expected.
"""

import argparse
import calendar
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "day-trader-skill/2.1 (market data client)"
ALPACA_DATA_URL = "https://data.alpaca.markets"
YAHOO_HOSTS = ("query2.finance.yahoo.com", "query1.finance.yahoo.com")
SOURCES = ("auto", "alpaca", "yahoo")
FEEDS = ("iex", "sip")
BACKOFF = 5.0       # seconds before the one retry after a 429 or a 5xx
PAGE_LIMIT = 10000  # Alpaca's maximum bars per page
MAX_PAGES = 60
INTERVALS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "1d": 86400}
ALPACA_TF = {"1m": "1Min", "5m": "5Min", "15m": "15Min", "1h": "1Hour", "1d": "1Day"}
DEFAULTS = {"source": "auto", "alpaca_feed": "iex", "stale_after_intervals": 2,
            "compare_warn_pct": 0.5, "regular_only": True}
IEX_NOTE = ("IEX is one exchange: its volume is a fraction of the whole market's and its prices "
            "can differ a little from Yahoo's consolidated ones. That is expected, not an error.")

_urlopen = urllib.request.urlopen   # tests swap these two
_sleep = time.sleep


class DataError(Exception):
    """A data problem, in one plain line."""


# ---------------------------------------------------------------- time (New York, no zoneinfo)

def _nth_sunday(year, month, n):
    first = datetime.date(year, month, 1)
    return 1 + (6 - first.weekday()) % 7 + 7 * (n - 1)


def _utc(epoch):
    return datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc).replace(tzinfo=None)


def et_offset_hours(utc_naive):
    """-4 in daylight time, -5 otherwise (US rule: second Sunday of March to first Sunday of November)."""
    y = utc_naive.year
    start = datetime.datetime(y, 3, _nth_sunday(y, 3, 2), 7, 0)
    end = datetime.datetime(y, 11, _nth_sunday(y, 11, 1), 6, 0)
    return -4 if start <= utc_naive < end else -5


def to_et(epoch):
    """Epoch seconds -> naive datetime in New York time."""
    u = _utc(epoch)
    return u + datetime.timedelta(hours=et_offset_hours(u))


def et_epoch(day, hour, minute):
    """Epoch of `hour:minute` New York time on `day` (a date)."""
    guess = datetime.datetime(day.year, day.month, day.day, hour, minute)
    off = et_offset_hours(guess + datetime.timedelta(hours=5))
    return calendar.timegm((guess - datetime.timedelta(hours=off)).timetuple())


def session_of(epoch):
    """'regular' (9:30 to 16:00 on a weekday), 'pre', 'after' or 'closed'."""
    t = to_et(epoch)
    if t.weekday() >= 5:
        return "closed"
    m = t.hour * 60 + t.minute
    if 570 <= m < 960:
        return "regular"
    if 240 <= m < 570:
        return "pre"
    if 960 <= m < 1200:
        return "after"
    return "closed"


def parse_ts(text):
    """RFC 3339 ('2026-10-19T13:30:00Z') -> epoch seconds."""
    m = re.match(r"^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:\.\d+)?(Z|[+-]\d\d:\d\d)$", str(text))
    if not m:
        raise DataError("not a timestamp: %r" % (text,))
    y, mo, d, h, mi, s = [int(x) for x in m.groups()[:6]]
    t = calendar.timegm((y, mo, d, h, mi, s))
    z = m.group(7)
    if z != "Z":
        sign = 1 if z[0] == "+" else -1
        t -= sign * (int(z[1:3]) * 3600 + int(z[4:6]) * 60)
    return t


def iso(epoch):
    return _utc(epoch).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- settings and keys

def read_config(path="trader/config.json"):
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            cfg = json.load(fh)
    except (OSError, ValueError) as e:
        raise DataError("%s is not valid JSON: %s" % (path, e))
    return cfg if isinstance(cfg, dict) else {}


def settings(source=None, config_path="trader/config.json", config=None):
    """The data settings: DEFAULTS, then config 'data', then the --source flag."""
    cfg = config if config is not None else read_config(config_path)
    out = dict(DEFAULTS)
    data = cfg.get("data") if isinstance(cfg.get("data"), dict) else {}
    for k in DEFAULTS:
        if k in data:
            out[k] = data[k]
    if source:
        out["source"] = source
    if out["source"] not in SOURCES:
        raise DataError("data source must be one of %s, not %r" % (", ".join(SOURCES), out["source"]))
    out["alpaca_feed"] = str(out["alpaca_feed"]).lower()
    if out["alpaca_feed"] not in FEEDS:
        raise DataError("alpaca_feed must be iex or sip, not %r" % out["alpaca_feed"])
    return out


def alpaca_keys():
    """(key, secret) from the environment, or None. Never logged."""
    for k, s in (("ALPACA_API_KEY", "ALPACA_SECRET_KEY"), ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY")):
        if os.environ.get(k) and os.environ.get(s):
            return os.environ[k], os.environ[s]
    return None


def choose_source(st):
    """-> (source, why). 'alpaca' or 'yahoo'."""
    mode = st["source"]
    if mode == "yahoo":
        return "yahoo", "source is yahoo"
    if alpaca_keys():
        return "alpaca", "source is %s and the Alpaca keys are set" % mode
    if mode == "alpaca":
        raise DataError("source is alpaca but ALPACA_API_KEY and ALPACA_SECRET_KEY are not set")
    return "yahoo", "no Alpaca keys set, using Yahoo"


# ---------------------------------------------------------------- Alpaca REST

def _data_url():
    return os.environ.get("ALPACA_DATA_URL") or ALPACA_DATA_URL


def _message(body):
    try:
        return str(json.loads(body).get("message") or "")[:200]
    except Exception:
        return ""


def alpaca_get(path, params, feed):
    """GET one Alpaca data path -> parsed JSON. One retry after a 429 or 5xx. Keys never leave the headers."""
    keys = alpaca_keys()
    if not keys:
        raise DataError("the Alpaca keys are not set (ALPACA_API_KEY and ALPACA_SECRET_KEY)")
    url = "%s%s?%s" % (_data_url(), path, urllib.parse.urlencode(params))
    headers = {"APCA-API-KEY-ID": keys[0], "APCA-API-SECRET-KEY": keys[1],
               "Accept": "application/json", "User-Agent": UA}
    last = "no answer"
    for attempt in (0, 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with _urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            code = e.code
            try:
                body = e.read().decode("utf-8", "replace")
            except Exception:
                body = ""
            finally:
                e.close()
            msg = _message(body)
            if code == 401:
                raise DataError("Alpaca rejected the API keys (HTTP 401): check them in your environment")
            if code == 403:
                raise DataError("Alpaca refused the request (HTTP 403%s). Your plan may not include the %s feed; "
                                "this tool does not switch feeds by itself: set data.alpaca_feed"
                                % (": " + msg if msg else "", feed))
            if code in (400, 422):
                raise DataError("Alpaca did not accept the request (HTTP %d)%s" % (code, ": " + msg if msg else ""))
            last = "HTTP %d" % code
            if (code == 429 or code >= 500) and attempt == 0:
                _sleep(BACKOFF)
                continue
            if code == 429:
                raise DataError("Alpaca is rate limiting (HTTP 429): wait a minute and try again")
            raise DataError("Alpaca answered %s" % last)
        except urllib.error.URLError as e:
            raise DataError("could not reach Alpaca: %s" % (getattr(e, "reason", e),))
        except ValueError:
            raise DataError("Alpaca returned something that is not JSON")
        except OSError as e:
            raise DataError("could not reach Alpaca: %s" % (e,))
    raise DataError("Alpaca answered %s" % last)


def _bar_from_row(row, interval):
    try:
        t = parse_ts(row["t"])
        o, h, lo, c = (float(row[k]) for k in ("o", "h", "l", "c"))
        v = int(row.get("v") or 0)
    except (KeyError, TypeError, ValueError, DataError):
        return None
    if interval == "1d":    # Alpaca stamps a day at midnight New York time; Yahoo stamps the open
        e = to_et(t)
        t = et_epoch(e.date(), 9, 30)
    return {"t": t, "o": o, "h": h, "l": lo, "c": c, "v": v}


def parse_alpaca_doc(doc, interval, symbol=None):
    """An Alpaca bars answer -> {SYM: [bars]}. Handles the one-symbol and many-symbol shapes."""
    if not isinstance(doc, dict):
        raise DataError("Alpaca returned something unexpected")
    rows = doc.get("bars")
    out = {}
    if isinstance(rows, list):
        sym = str(doc.get("symbol") or symbol or "").upper()
        out[sym] = [b for b in (_bar_from_row(r, interval) for r in rows) if b]
    elif isinstance(rows, dict):
        for sym, lst in rows.items():
            out[str(sym).upper()] = [b for b in (_bar_from_row(r, interval) for r in (lst or [])) if b]
    else:
        raise DataError("Alpaca returned something unexpected")
    return out


def alpaca_bars(symbols, interval, start, end=None, feed="iex"):
    """Paged download -> {SYM: [bars]} (oldest first, raw, not split-adjusted)."""
    if interval not in ALPACA_TF:
        raise DataError("interval must be one of %s" % ", ".join(sorted(INTERVALS)))
    syms = [s.upper() for s in symbols]
    params = {"symbols": ",".join(syms), "timeframe": ALPACA_TF[interval], "start": iso(start),
              "limit": PAGE_LIMIT, "adjustment": "raw", "feed": feed, "sort": "asc"}
    if end:
        params["end"] = iso(end)
    out = dict((s, []) for s in syms)
    for _ in range(MAX_PAGES):
        doc = alpaca_get("/v2/stocks/bars", params, feed)
        for sym, bars in parse_alpaca_doc(doc, interval).items():
            out.setdefault(sym, []).extend(bars)
        token = doc.get("next_page_token")
        if not token:
            break
        params["page_token"] = token
    else:
        raise DataError("Alpaca kept paging: asked for too much data at once")
    for sym in out:
        seen = {}
        for b in out[sym]:
            seen[b["t"]] = b
        out[sym] = [seen[t] for t in sorted(seen)]
    return out


# ---------------------------------------------------------------- ranges, series, validation

def range_plan(rng):
    """Yahoo-style range -> (calendar days to ask for, sessions to keep or None)."""
    m = re.match(r"^(\d+)(d|mo|y)$", str(rng))
    if not m:
        raise DataError("range must look like 1d, 5d, 1mo, 60d, 3mo, 1y: %r" % (rng,))
    n, unit = int(m.group(1)), m.group(2)
    if unit == "d" and n <= 5:
        return n * 2 + 6, n
    if unit == "d":
        return n + 2, None
    return (n * 31 if unit == "mo" else n * 366) + 2, None


def keep_regular(bars):
    return [b for b in bars if session_of(b["t"]) == "regular"]


def keep_last_sessions(bars, n):
    days = sorted(set(to_et(b["t"]).date() for b in bars))
    keep = set(days[-n:])
    return [b for b in bars if to_et(b["t"]).date() in keep]


def validate(series, now=None, stale_after=None):
    """-> (status, reasons). INVALID beats STALE beats OK. Staleness is judged only
    when `now` falls in a regular session."""
    bars = series["bars"]
    reasons = []
    step = INTERVALS.get(series.get("interval") or "", 0)
    if not bars:
        return "INVALID", ["no bars"]
    last_t = None
    for b in bars:
        if not all(isinstance(b.get(k), (int, float)) and b[k] > 0 for k in ("o", "h", "l", "c")):
            reasons.append("a price is missing or not positive at %s" % iso(b["t"]))
            break
        if b["h"] < b["l"]:
            reasons.append("high below low at %s" % iso(b["t"]))
            break
        if not (b["l"] - 1e-9 <= b["o"] <= b["h"] + 1e-9 and b["l"] - 1e-9 <= b["c"] <= b["h"] + 1e-9):
            reasons.append("open or close outside the high-low range at %s" % iso(b["t"]))
            break
        if b["v"] < 0:
            reasons.append("negative volume at %s" % iso(b["t"]))
            break
        if last_t is not None and b["t"] <= last_t:
            reasons.append("timestamps are not increasing at %s" % iso(b["t"]))
            break
        if step and step < 86400 and b["t"] % step:
            reasons.append("a bar is off the %s grid at %s" % (series["interval"], iso(b["t"])))
            break
        last_t = b["t"]
    if reasons:
        return "INVALID", reasons
    if now is not None and step and step < 86400 and session_of(now) == "regular":
        age = now - bars[-1]["t"]
        limit = (stale_after or DEFAULTS["stale_after_intervals"]) * step
        if to_et(bars[-1]["t"]).date() != to_et(now).date():
            return "STALE", ["no bar yet today during the session (last: %s)" % iso(bars[-1]["t"])]
        if age > limit:
            return "STALE", ["last bar is %d minutes old (limit %d)" % (age // 60, limit // 60)]
    return "OK", []


def make_series(symbol, interval, bars, source, feed, now=None, stale_after=None, notes=None):
    s = {"symbol": symbol.upper(), "source": source, "feed": feed, "interval": interval, "bars": bars,
         "fetched_at": int(now if now is not None else time.time()), "notes": list(notes or [])}
    s["status"], s["reasons"] = validate(s, now, stale_after)
    return s


def get_alpaca_series(symbol, interval, rng, st, now=None, check_stale=True):
    """One symbol from Alpaca -> series dict. Raises DataError.
    check_stale=False judges the bars themselves but not their age (history, replays)."""
    clock = int(now if now is not None else time.time())
    days, sessions = range_plan(rng)
    got = alpaca_bars([symbol], interval, clock - days * 86400, clock, st["alpaca_feed"])
    bars = got.get(symbol.upper()) or next(iter(got.values()), [])
    if interval != "1d" and st.get("regular_only", True):
        bars = keep_regular(bars)
    if sessions and interval != "1d":
        bars = keep_last_sessions(bars, sessions)
    elif sessions:
        bars = bars[-sessions:]
    notes = [IEX_NOTE] if st["alpaca_feed"] == "iex" else []
    s = make_series(symbol, interval, bars, "alpaca", st["alpaca_feed"],
                    clock if check_stale else None, st["stale_after_intervals"], notes)
    s["fetched_at"] = clock
    return s


def previous_close(symbol, st, now=None):
    """Close of the last daily bar before today (New York), or None."""
    clock = int(now if now is not None else time.time())
    try:
        bars = alpaca_bars([symbol], "1d", clock - 12 * 86400, clock, st["alpaca_feed"]).get(symbol.upper()) or []
    except DataError:
        return None
    today = to_et(clock).date()
    prior = [b for b in bars if to_et(b["t"]).date() < today]
    return prior[-1]["c"] if prior else None


# ---------------------------------------------------------------- the Yahoo shape (what the skills read)

def yahoo_symbol(sym):
    return sym.upper().replace(".", "-")


def yahoo_result(series, prev_close=None, now=None):
    """A series -> one Yahoo chart 'result': {meta, timestamp, indicators}."""
    bars = series["bars"]
    clock = int(now if now is not None else series.get("fetched_at") or time.time())
    step = INTERVALS.get(series.get("interval") or "", 300)
    rmt = min(clock, bars[-1]["t"] + step) if bars else clock
    meta = {"symbol": yahoo_symbol(series["symbol"]), "currency": "USD", "exchangeName": "NMS",
            "instrumentType": "EQUITY", "exchangeTimezoneName": "America/New_York",
            "dataGranularity": series.get("interval"), "regularMarketTime": rmt,
            "source": series.get("source"), "feed": series.get("feed"),
            "dataStatus": series.get("status"), "dataReasons": series.get("reasons") or []}
    if prev_close:
        meta["previousClose"] = prev_close
        meta["chartPreviousClose"] = prev_close
    if bars:
        meta["regularMarketPrice"] = bars[-1]["c"]
    return {"meta": meta, "timestamp": [b["t"] for b in bars],
            "indicators": {"quote": [{"open": [b["o"] for b in bars], "high": [b["h"] for b in bars],
                                      "low": [b["l"] for b in bars], "close": [b["c"] for b in bars],
                                      "volume": [b["v"] for b in bars]}]}}


def chart_text(series, prev_close=None, now=None):
    return json.dumps({"chart": {"result": [yahoo_result(series, prev_close, now)], "error": None}})


def spark_text(series_list):
    """Several series -> a Yahoo spark answer."""
    items = [{"symbol": yahoo_symbol(s["symbol"]), "response": [yahoo_result(s)]} for s in series_list]
    return json.dumps({"spark": {"result": items, "error": None}})


def looks_like_alpaca(text):
    """True when `text` is a raw Alpaca bars answer (not a Yahoo chart or spark)."""
    if not isinstance(text, str) or '"bars"' not in text[:4000]:
        return False
    try:
        doc = json.loads(text)
    except ValueError:
        return False
    return isinstance(doc, dict) and "bars" in doc and "chart" not in doc and "spark" not in doc


def normalize_text(text, symbol=None, interval=None):
    """If `text` is an Alpaca bars answer, return it as a Yahoo chart; else return it unchanged."""
    if not looks_like_alpaca(text):
        return text
    doc = json.loads(text)
    rows = doc["bars"]
    if isinstance(rows, dict):
        want = (symbol or "").upper()
        key = want if want in rows else (next(iter(rows)) if len(rows) == 1 else None)
        if key is None:
            raise DataError("this Alpaca file holds several symbols: pick one of %s" % ", ".join(sorted(rows)))
        doc = {"bars": rows[key], "symbol": key}
    sym = str(doc.get("symbol") or symbol or "").upper()
    if not interval:
        times = []
        for r in doc["bars"][:50]:
            try:
                times.append(parse_ts(r["t"]))
            except (KeyError, DataError):
                pass
        gaps = sorted(b - a for a, b in zip(times, times[1:]) if b > a)
        step = gaps[0] if gaps else 300
        interval = dict((v, k) for k, v in INTERVALS.items()).get(step, "5m")
    bars = parse_alpaca_doc(doc, interval, sym)[sym]
    s = make_series(sym, interval, bars, "alpaca", "file", None, None, [])
    if s["status"] == "INVALID":
        raise DataError("the Alpaca data for %s failed its checks: %s" % (sym, "; ".join(s["reasons"])))
    return chart_text(s, now=bars[-1]["t"] + INTERVALS[interval] if bars else None)


# ---------------------------------------------------------------- what the skills call

def fetch_chart_text(symbol, interval, rng, st, yahoo_fetch, now=None, check_stale=True):
    """-> (chart text, source used, note or None).
    `yahoo_fetch` is the skill's own Yahoo download: a function taking no arguments and returning text."""
    src, why = choose_source(st)
    if src == "yahoo":
        return yahoo_fetch(), "yahoo", (None if st["source"] == "yahoo" else why)
    try:
        s = get_alpaca_series(symbol, interval, rng, st, now, check_stale)
        if s["status"] == "INVALID":
            raise DataError("Alpaca data for %s failed its checks: %s" % (symbol, "; ".join(s["reasons"])))
        prev = previous_close(symbol, st, now) if interval != "1d" else None
        return chart_text(s, prev, now), "alpaca", None
    except DataError as e:
        if st["source"] != "auto":
            raise
        return yahoo_fetch(), "yahoo", "Alpaca failed (%s): used Yahoo instead" % e


# ---------------------------------------------------------------- Yahoo, for compare and the CLI

def yahoo_chart_text(symbol, interval, rng):
    last = "no answer"
    for host in YAHOO_HOSTS:
        url = "https://%s/v8/finance/chart/%s?range=%s&interval=%s" % (host, yahoo_symbol(symbol), rng, interval)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; day-trader-skill)"})
            with _urlopen(req, timeout=20) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last = "HTTP %d" % e.code
            e.close()
        except (urllib.error.URLError, OSError) as e:
            last = str(getattr(e, "reason", e))
    raise DataError("Yahoo answered %s for %s" % (last, symbol.upper()))


def bars_from_yahoo(text, symbol, interval):
    try:
        res = json.loads(text)["chart"]["result"][0]
        q = res["indicators"]["quote"][0]
        stamps = res.get("timestamp") or []
    except (ValueError, KeyError, TypeError, IndexError):
        raise DataError("Yahoo returned something unexpected for %s" % symbol.upper())
    bars = []
    for i, t in enumerate(stamps):
        row = [(q.get(k) or [None] * len(stamps))[i] for k in ("open", "high", "low", "close", "volume")]
        if t is None or None in row[:4]:
            continue
        bars.append({"t": int(t), "o": float(row[0]), "h": float(row[1]), "l": float(row[2]),
                     "c": float(row[3]), "v": int(row[4] or 0)})
    return bars


def compare(a, b, warn_pct=0.5):
    """Two series of the same symbol and interval -> a report. Only bars both have are compared (closes)."""
    if a["interval"] != b["interval"]:
        raise DataError("cannot compare %s bars with %s bars" % (a["interval"], b["interval"]))
    ia = dict((x["t"], x) for x in a["bars"])
    ib = dict((x["t"], x) for x in b["bars"])
    common = sorted(set(ia) & set(ib))
    diffs = []
    for t in common:
        d = ia[t]["c"] - ib[t]["c"]
        diffs.append({"t": t, "a": ia[t]["c"], "b": ib[t]["c"], "diff": round(d, 4),
                      "pct": round(100.0 * d / ib[t]["c"], 4) if ib[t]["c"] else None})
    pcts = [abs(d["pct"]) for d in diffs if d["pct"] is not None]
    return {"symbol": a["symbol"], "interval": a["interval"], "a": "%s/%s" % (a["source"], a["feed"]),
            "b": "%s/%s" % (b["source"], b["feed"]), "bars_a": len(ia), "bars_b": len(ib),
            "common": len(common), "only_a": len(set(ia) - set(ib)), "only_b": len(set(ib) - set(ia)),
            "max_pct": round(max(pcts), 4) if pcts else None,
            "mean_pct": round(sum(pcts) / len(pcts), 4) if pcts else None,
            "warn_pct": warn_pct, "warn": bool(pcts) and max(pcts) > warn_pct,
            "worst": sorted(diffs, key=lambda d: -abs(d["pct"] or 0))[:3], "note": IEX_NOTE}


# ---------------------------------------------------------------- command line

def _print_series(s, as_json):
    if as_json:
        print(json.dumps(s, indent=2))
        return
    bars = s["bars"]
    print("%s %s bars from %s%s: %d bars, status %s" % (
        s["symbol"], s["interval"], s["source"], "/" + s["feed"] if s.get("feed") else "", len(bars), s["status"]))
    for r in s["reasons"]:
        print("  - " + r)
    for b in bars[-5:]:
        print("  %s  o %.2f h %.2f l %.2f c %.2f v %d" % (
            to_et(b["t"]).strftime("%Y-%m-%d %H:%M"), b["o"], b["h"], b["l"], b["c"], b["v"]))
    for n in s["notes"]:
        print("  note: " + n)


def get_series_any(symbol, interval, rng, st, now=None, offline=None):
    """One series from a saved file (Alpaca or Yahoo shape) or live, by the source setting."""
    if offline:
        with open(offline, encoding="utf-8") as fh:
            text = normalize_text(fh.read(), symbol, interval)
        bars = bars_from_yahoo(text, symbol, interval)
        meta = json.loads(text)["chart"]["result"][0]["meta"]
        return make_series(symbol, interval, bars, meta.get("source") or "yahoo", meta.get("feed"), None, None, [])
    text, used, note = fetch_chart_text(symbol, interval, rng, st,
                                        lambda: yahoo_chart_text(symbol, interval, rng), now)
    meta = json.loads(text)["chart"]["result"][0].get("meta") or {}
    return make_series(symbol, interval, bars_from_yahoo(text, symbol, interval), used, meta.get("feed"),
                       now, st["stale_after_intervals"], [note] if note else [])


def cmd_check(a, st):
    keys = alpaca_keys()
    print("source setting : %s" % st["source"])
    print("Alpaca keys    : %s" % ("set" if keys else "not set (ALPACA_API_KEY, ALPACA_SECRET_KEY)"))
    print("Alpaca feed    : %s" % st["alpaca_feed"])
    try:
        src, why = choose_source(st)
        print("would use      : %s (%s)" % (src, why))
    except DataError as e:
        print("would use      : nothing (%s)" % e)
        return 1
    if a.ping:
        if not keys:
            print("ping           : skipped, no keys")
            return 1
        try:
            s = get_alpaca_series("AAPL", "1d", "5d", st, check_stale=False)
            print("ping           : ok, %d daily bars for AAPL on the %s feed" % (len(s["bars"]), st["alpaca_feed"]))
        except DataError as e:
            print("ping           : failed: %s" % e)
            return 1
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="marketdata.py", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd")
    c = sub.add_parser("check", help="are the keys set, which feed, which source")
    c.add_argument("--ping", action="store_true", help="one real request to Alpaca")
    for name in ("bars", "compare"):
        q = sub.add_parser(name)
        q.add_argument("symbol")
        q.add_argument("--interval", default="5m", choices=sorted(INTERVALS))
        q.add_argument("--range", default="1d", dest="rng")
        q.add_argument("--json", action="store_true")
        if name == "bars":
            q.add_argument("--source", choices=SOURCES)
            q.add_argument("--offline", metavar="FILE", help="a saved Alpaca or Yahoo file")
        else:
            q.add_argument("--alpaca-file")
            q.add_argument("--yahoo-file")
    for q in sub.choices.values():
        q.add_argument("--config", default="trader/config.json")
        q.add_argument("--now", help="pin the clock: epoch seconds")
    return p


def main(argv=None):
    p = build_parser()
    a = p.parse_args(argv)
    if not a.cmd:
        p.print_help()
        return 2
    try:
        st = settings(getattr(a, "source", None), a.config)
        now = int(a.now) if a.now else None
        if a.cmd == "check":
            return cmd_check(a, st)
        if a.cmd == "bars":
            _print_series(get_series_any(a.symbol, a.interval, a.rng, st, now, a.offline), a.json)
            return 0
        if a.alpaca_file and a.yahoo_file:
            sa = get_series_any(a.symbol, a.interval, a.rng, st, now, a.alpaca_file)
            sy = get_series_any(a.symbol, a.interval, a.rng, st, now, a.yahoo_file)
        else:
            sa = get_alpaca_series(a.symbol, a.interval, a.rng, st, now, check_stale=False)
            sy = make_series(a.symbol, a.interval, bars_from_yahoo(
                yahoo_chart_text(a.symbol, a.interval, a.rng), a.symbol, a.interval), "yahoo", None)
        rep = compare(sa, sy, st["compare_warn_pct"])
        if a.json:
            print(json.dumps(rep, indent=2))
        else:
            print("%s %s: %s against %s" % (rep["symbol"], rep["interval"], rep["a"], rep["b"]))
            print("  bars: %d and %d, %d in common (%d only in the first, %d only in the second)" % (
                rep["bars_a"], rep["bars_b"], rep["common"], rep["only_a"], rep["only_b"]))
            if rep["max_pct"] is not None:
                print("  close difference: mean %.3f %%, largest %.3f %% (warn above %.2f %%)%s" % (
                    rep["mean_pct"], rep["max_pct"], rep["warn_pct"], "  WARNING" if rep["warn"] else ""))
            print("  note: " + rep["note"])
        return 0
    except DataError as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
