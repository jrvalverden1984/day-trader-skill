import calendar
import contextlib
import copy
import io
import json
import os
import unittest
import urllib.error
import urllib.parse
from unittest import mock

from _load import FIX, load

md = load("trader-data", "marketdata")
entry = load("trader-entry", "entry")
alerts = load("trader-alerts", "alerts")
news = load("trader-news", "news")
scan = load("trader-scanner", "scan")

ALPACA_FILE = os.path.join(FIX, "trader-data", "alpaca-TSLA-2026-10-19-5m.json")
MULTI_FILE = os.path.join(FIX, "trader-data", "alpaca-multi-2026-10-19-5m.json")
YAHOO_FILE = os.path.join(FIX, "trader-entry", "TSLA-2026-10-19-5m.json")
KEY, SECRET = "PKTESTKEY000111", "SECRETVALUE222333"
NOW = calendar.timegm((2026, 10, 19, 14, 50, 0))     # 10:50 New York, last bar is 10:45


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def load_json(path):
    return json.loads(read(path))


class Resp:
    def __init__(self, body):
        self.body = body.encode("utf-8")

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def http_error(code, body=""):
    return urllib.error.HTTPError("http://x", code, "err", {}, io.BytesIO(body.encode("utf-8")))


class FakeNet:
    """Swaps the module's urlopen and sleep. `handler(url)` returns a body string or an Exception."""

    def __init__(self, handler, mod=None):
        self.handler = handler
        self.mod = mod or md        # the skills load their own copy of the module: patch that one
        self.calls = []
        self.sleeps = []

    def __enter__(self):
        self.p1 = mock.patch.object(self.mod, "_urlopen", self.opener)
        self.p2 = mock.patch.object(self.mod, "_sleep", self.sleeps.append)
        self.p1.start()
        self.p2.start()
        return self

    def __exit__(self, *a):
        self.p1.stop()
        self.p2.stop()

    def opener(self, req, timeout=None):
        self.calls.append(req)
        out = self.handler(req.full_url)
        if isinstance(out, Exception):
            raise out
        return Resp(out)


def query_of(url):
    return dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))


QUOTES_FILE = os.path.join(FIX, "trader-data", "alpaca-quotes-2026-10-19.json")


def bars_handler(url):
    """Alpaca's answer for the symbols and timeframe asked, from the real capture of 2026-10-19:
    5-minute bars to 10:45 New York and daily bars to 2026-10-16, for TSLA AAPL AXP BAC GOOGL KO."""
    q = query_of(url)
    doc = load_json(QUOTES_FILE)["1Day" if q.get("timeframe") == "1Day" else "5Min"]
    want = [s for s in q.get("symbols", "TSLA").split(",") if s]
    doc["bars"] = dict((s, r) for s, r in doc["bars"].items() if s in want)
    return json.dumps(doc)


def with_keys():
    return mock.patch.dict(os.environ, {"ALPACA_API_KEY": KEY, "ALPACA_SECRET_KEY": SECRET})


def without_keys():
    clean = dict((k, v) for k, v in os.environ.items()
                 if k not in ("ALPACA_API_KEY", "ALPACA_SECRET_KEY", "APCA_API_KEY_ID", "APCA_API_SECRET_KEY"))
    return mock.patch.dict(os.environ, clean, clear=True)


def bar(t, o, h, l, c, v=100):
    return {"t": t, "o": o, "h": h, "l": l, "c": c, "v": v}


def utc_naive(*parts):
    return md._utc(calendar.timegm(parts))


class Time(unittest.TestCase):
    def test_new_york_time_in_summer_and_winter(self):
        self.assertEqual(md.to_et(calendar.timegm((2026, 10, 19, 13, 30, 0))).strftime("%H:%M"), "09:30")
        self.assertEqual(md.to_et(calendar.timegm((2026, 12, 15, 14, 30, 0))).strftime("%H:%M"), "09:30")

    def test_dst_switch_days_2026(self):
        self.assertEqual(md.et_offset_hours(utc_naive(2026, 3, 8, 6, 59, 0)), -5)
        self.assertEqual(md.et_offset_hours(utc_naive(2026, 3, 8, 7, 0, 0)), -4)
        self.assertEqual(md.et_offset_hours(utc_naive(2026, 11, 1, 5, 59, 0)), -4)
        self.assertEqual(md.et_offset_hours(utc_naive(2026, 11, 1, 6, 0, 0)), -5)

    def test_et_epoch_is_the_inverse(self):
        import datetime
        self.assertEqual(md.et_epoch(datetime.date(2026, 10, 19), 9, 30), calendar.timegm((2026, 10, 19, 13, 30, 0)))
        self.assertEqual(md.et_epoch(datetime.date(2026, 12, 15), 9, 30), calendar.timegm((2026, 12, 15, 14, 30, 0)))

    def test_sessions(self):
        def mon(h, m):
            return calendar.timegm((2026, 10, 19, h + 4, m, 0))
        self.assertEqual(md.session_of(mon(9, 29)), "pre")
        self.assertEqual(md.session_of(mon(9, 30)), "regular")
        self.assertEqual(md.session_of(mon(15, 59)), "regular")
        self.assertEqual(md.session_of(mon(16, 0)), "after")
        self.assertEqual(md.session_of(mon(21, 0)), "closed")
        self.assertEqual(md.session_of(calendar.timegm((2026, 10, 17, 16, 0, 0))), "closed")   # Saturday

    def test_parse_ts(self):
        self.assertEqual(md.parse_ts("2026-10-19T13:30:00Z"), calendar.timegm((2026, 10, 19, 13, 30, 0)))
        self.assertEqual(md.parse_ts("2026-10-19T13:30:00.250Z"), calendar.timegm((2026, 10, 19, 13, 30, 0)))
        self.assertEqual(md.parse_ts("2026-10-19T09:30:00-04:00"), calendar.timegm((2026, 10, 19, 13, 30, 0)))
        with self.assertRaises(md.DataError):
            md.parse_ts("yesterday")


class Settings(unittest.TestCase):
    def test_defaults(self):
        st = md.settings(config={})
        self.assertEqual((st["source"], st["alpaca_feed"]), ("auto", "iex"))

    def test_config_and_flag(self):
        st = md.settings(config={"data": {"alpaca_feed": "SIP", "source": "alpaca"}})
        self.assertEqual((st["source"], st["alpaca_feed"]), ("alpaca", "sip"))
        self.assertEqual(md.settings("yahoo", config={"data": {"source": "alpaca"}})["source"], "yahoo")

    def test_bad_values(self):
        with self.assertRaises(md.DataError):
            md.settings("nasdaq", config={})
        with self.assertRaises(md.DataError):
            md.settings(config={"data": {"alpaca_feed": "otc"}})

    def test_choose_source(self):
        with without_keys():
            self.assertEqual(md.choose_source(md.settings("auto", config={}))[0], "yahoo")
            self.assertEqual(md.choose_source(md.settings("yahoo", config={}))[0], "yahoo")
            with self.assertRaises(md.DataError):
                md.choose_source(md.settings("alpaca", config={}))
        with with_keys():
            self.assertEqual(md.choose_source(md.settings("auto", config={}))[0], "alpaca")
            self.assertEqual(md.choose_source(md.settings("yahoo", config={}))[0], "yahoo")

    def test_alpacas_own_variable_names_work(self):
        with without_keys(), mock.patch.dict(os.environ, {"APCA_API_KEY_ID": KEY, "APCA_API_SECRET_KEY": SECRET}):
            self.assertEqual(md.alpaca_keys(), (KEY, SECRET))


class Download(unittest.TestCase):
    def test_one_page_and_the_request_is_a_read_only_get_with_the_feed(self):
        with with_keys(), FakeNet(bars_handler) as net:
            got = md.alpaca_bars(["TSLA"], "5m", NOW - 86400, NOW, "iex")
        self.assertEqual(len(got["TSLA"]), 16)
        q = query_of(net.calls[0].full_url)
        self.assertEqual((q["feed"], q["timeframe"], q["adjustment"]), ("iex", "5Min", "raw"))
        self.assertTrue(net.calls[0].full_url.startswith("https://data.alpaca.markets/v2/stocks/bars?"))
        self.assertEqual(net.calls[0].get_method(), "GET")

    def test_paging_follows_the_token(self):
        pages = [json.dumps({"bars": {"A": [{"t": "2026-10-19T13:30:00Z", "o": 1, "h": 2, "l": 1, "c": 2, "v": 5}]},
                             "next_page_token": "tok1"}),
                 json.dumps({"bars": {"A": [{"t": "2026-10-19T13:35:00Z", "o": 2, "h": 3, "l": 2, "c": 3, "v": 5}]},
                             "next_page_token": None})]
        seen = []

        def handler(url):
            seen.append(query_of(url).get("page_token"))
            return pages[len(seen) - 1]
        with with_keys(), FakeNet(handler):
            got = md.alpaca_bars(["A"], "5m", NOW - 3600, NOW)
        self.assertEqual(seen, [None, "tok1"])
        self.assertEqual([b["c"] for b in got["A"]], [2.0, 3.0])

    def test_no_keys_is_an_error_before_any_request(self):
        with without_keys(), FakeNet(bars_handler) as net:
            with self.assertRaises(md.DataError):
                md.alpaca_bars(["TSLA"], "5m", NOW - 3600, NOW)
        self.assertEqual(net.calls, [])

    def test_401_names_the_keys_but_never_prints_them(self):
        with with_keys(), FakeNet(lambda u: http_error(401, '{"message":"forbidden"}')):
            with self.assertRaises(md.DataError) as cm:
                md.alpaca_bars(["TSLA"], "5m", NOW - 3600, NOW)
        self.assertIn("401", str(cm.exception))
        self.assertNotIn(KEY, str(cm.exception))
        self.assertNotIn(SECRET, str(cm.exception))

    def test_403_does_not_fall_back_to_another_feed(self):
        body = '{"message":"subscription does not permit querying recent SIP data"}'
        with with_keys(), FakeNet(lambda u: http_error(403, body)) as net:
            with self.assertRaises(md.DataError) as cm:
                md.alpaca_bars(["TSLA"], "5m", NOW - 3600, NOW, "sip")
        self.assertEqual(len(net.calls), 1)                      # no second try on iex
        self.assertEqual(query_of(net.calls[0].full_url)["feed"], "sip")
        self.assertIn("sip", str(cm.exception))
        self.assertIn("does not switch feeds", str(cm.exception))

    def test_429_retries_once(self):
        answers = [http_error(429), bars_handler("?timeframe=5Min")]
        with with_keys(), FakeNet(lambda u: answers.pop(0)) as net:
            got = md.alpaca_bars(["TSLA"], "5m", NOW - 3600, NOW)
        self.assertEqual(len(got["TSLA"]), 16)
        self.assertEqual(net.sleeps, [md.BACKOFF])

    def test_429_twice_is_an_error(self):
        with with_keys(), FakeNet(lambda u: http_error(429)):
            with self.assertRaises(md.DataError) as cm:
                md.alpaca_bars(["TSLA"], "5m", NOW - 3600, NOW)
        self.assertIn("rate limiting", str(cm.exception))

    def test_network_down(self):
        with with_keys(), FakeNet(lambda u: urllib.error.URLError("no route")):
            with self.assertRaises(md.DataError) as cm:
                md.alpaca_bars(["TSLA"], "5m", NOW - 3600, NOW)
        self.assertIn("could not reach Alpaca", str(cm.exception))

    def test_daily_bars_are_stamped_at_the_open_like_yahoo(self):
        doc = {"bars": [{"t": "2026-10-16T04:00:00Z", "o": 1, "h": 2, "l": 1, "c": 2, "v": 5},
                        {"t": "2026-12-15T05:00:00Z", "o": 1, "h": 2, "l": 1, "c": 2, "v": 5}]}
        got = md.parse_alpaca_doc(doc, "1d", "X")["X"]
        self.assertEqual(got[0]["t"], calendar.timegm((2026, 10, 16, 13, 30, 0)))
        self.assertEqual(got[1]["t"], calendar.timegm((2026, 12, 15, 14, 30, 0)))


class Series(unittest.TestCase):
    def series(self, now=NOW, check_stale=True):
        with with_keys(), FakeNet(bars_handler):
            return md.get_alpaca_series("TSLA", "5m", "1d", md.settings(config={}), now, check_stale)

    def test_fixture_series_is_ok_and_says_where_it_came_from(self):
        s = self.series()
        self.assertEqual((s["source"], s["feed"], s["status"], len(s["bars"])), ("alpaca", "iex", "OK", 16))
        self.assertTrue(any("IEX" in n for n in s["notes"]))

    def test_old_last_bar_in_session_is_stale(self):
        s = self.series(NOW + 7200)       # 12:50, last bar still 10:45
        self.assertEqual(s["status"], "STALE")
        self.assertIn("minutes old", s["reasons"][0])

    def test_history_is_not_stale(self):
        self.assertEqual(self.series(NOW + 7200, check_stale=False)["status"], "OK")

    def test_after_the_close_nothing_is_stale(self):
        self.assertEqual(self.series(calendar.timegm((2026, 10, 19, 21, 0, 0)))["status"], "OK")

    def test_no_bar_today_during_the_session_is_stale(self):
        s = self.series(calendar.timegm((2026, 10, 20, 15, 0, 0)))     # next day 11:00, bars are from the 19th
        self.assertEqual(s["status"], "STALE")

    def test_extended_hours_are_dropped_by_default(self):
        rows = [{"t": "2026-10-19T12:00:00Z", "o": 1, "h": 2, "l": 1, "c": 2, "v": 5},      # 08:00 ET
                {"t": "2026-10-19T13:30:00Z", "o": 1, "h": 2, "l": 1, "c": 2, "v": 5}]

        def h(u):
            return json.dumps({"bars": {"X": rows}, "next_page_token": None})
        with with_keys(), FakeNet(h):
            s = md.get_alpaca_series("X", "5m", "1d", md.settings(config={}), NOW)
            self.assertEqual(len(s["bars"]), 1)
            s2 = md.get_alpaca_series("X", "5m", "1d", md.settings(config={"data": {"regular_only": False}}), NOW)
            self.assertEqual(len(s2["bars"]), 2)

    def test_range_keeps_the_last_n_sessions(self):
        rows = [{"t": "2026-10-%02dT13:30:00Z" % day, "o": 1, "h": 2, "l": 1, "c": 2, "v": 5} for day in (15, 16, 19)]

        def h(u):
            return json.dumps({"bars": {"X": rows}, "next_page_token": None})
        with with_keys(), FakeNet(h):
            s = md.get_alpaca_series("X", "5m", "1d", md.settings(config={}), NOW, False)
            self.assertEqual(len(s["bars"]), 1)
            s5 = md.get_alpaca_series("X", "5m", "5d", md.settings(config={}), NOW, False)
            self.assertEqual(len(s5["bars"]), 3)

    def test_range_plan(self):
        self.assertEqual(md.range_plan("1d")[1], 1)
        self.assertEqual(md.range_plan("5d")[1], 5)
        self.assertIsNone(md.range_plan("60d")[1])
        self.assertGreaterEqual(md.range_plan("3mo")[0], 93)
        with self.assertRaises(md.DataError):
            md.range_plan("forever")


class Validation(unittest.TestCase):
    T = calendar.timegm((2026, 10, 19, 13, 30, 0))

    def check(self, bars, interval="5m"):
        return md.validate({"bars": bars, "interval": interval})

    def test_good_bars(self):
        self.assertEqual(self.check([bar(self.T, 10, 11, 9, 10.5), bar(self.T + 300, 10.5, 12, 10, 11)])[0], "OK")

    def test_critical_rules_make_a_series_invalid(self):
        cases = {
            "high below low": [bar(self.T, 10, 9, 11, 10)],
            "zero price": [bar(self.T, 0, 11, 9, 10)],
            "close outside range": [bar(self.T, 10, 11, 9, 12)],
            "negative volume": [bar(self.T, 10, 11, 9, 10, -5)],
            "not increasing": [bar(self.T + 300, 10, 11, 9, 10), bar(self.T, 10, 11, 9, 10)],
            "off grid": [bar(self.T + 17, 10, 11, 9, 10)],
            "no bars": [],
        }
        for name, bars in cases.items():
            self.assertEqual(self.check(bars)[0], "INVALID", name)

    def test_invalid_beats_stale(self):
        s = {"bars": [bar(self.T, 10, 9, 11, 10)], "interval": "5m"}
        self.assertEqual(md.validate(s, now=self.T + 36000)[0], "INVALID")

    def test_invalid_alpaca_data_falls_back_to_yahoo_in_auto_and_fails_in_alpaca_mode(self):
        rows = [{"t": "2026-10-19T13:30:00Z", "o": 10, "h": 9, "l": 11, "c": 10, "v": 5}]

        def h(u):
            return json.dumps({"bars": {"TSLA": rows}, "next_page_token": None})
        with with_keys(), FakeNet(h):
            text, src, note = md.fetch_chart_text("TSLA", "5m", "1d", md.settings("auto", config={}),
                                                  lambda: "YAHOO", NOW)
            self.assertEqual((text, src), ("YAHOO", "yahoo"))
            self.assertIn("failed its checks", note)
            with self.assertRaises(md.DataError):
                md.fetch_chart_text("TSLA", "5m", "1d", md.settings("alpaca", config={}), lambda: "YAHOO", NOW)


class YahooShape(unittest.TestCase):
    def test_alpaca_text_becomes_a_chart_the_entry_skill_reads(self):
        text = md.normalize_text(read(ALPACA_FILE), "TSLA", "5m")
        ch = entry.parse_chart(text, "TSLA")
        self.assertEqual(ch["symbol"], "TSLA")
        self.assertEqual(len(ch["bars"]), 16)
        self.assertEqual(ch["meta"]["source"], "alpaca")

    def test_real_iex_bars_line_up_with_the_yahoo_fixture(self):
        """Real Alpaca iex capture against Yahoo's consolidated bars: same times, prices close, volume lower."""
        mine = entry.parse_chart(md.normalize_text(read(ALPACA_FILE), "TSLA", "5m"), "TSLA")["bars"]
        theirs = [b for b in entry.parse_chart(read(YAHOO_FILE), "TSLA")["bars"] if b["t"] % 300 == 0]
        self.assertEqual(len(mine), len(theirs))
        for a, b in zip(mine, theirs):
            self.assertEqual(a["t"], b["t"])
            for k in ("o", "h", "l", "c"):
                self.assertLess(abs(a[k] - b[k]) / b[k] * 100, 0.5, (k, a["t"]))
            self.assertTrue(0 < a["v"] < b["v"], a["t"])      # IEX is one exchange

    def test_yahoo_text_passes_through_untouched(self):
        y = read(YAHOO_FILE)
        self.assertIs(md.normalize_text(y), y)
        self.assertFalse(md.looks_like_alpaca(y))
        self.assertFalse(md.looks_like_alpaca("not json at all"))

    def test_interval_is_found_from_the_bars_when_not_given(self):
        text = md.normalize_text(read(ALPACA_FILE))
        self.assertEqual(json.loads(text)["chart"]["result"][0]["meta"]["dataGranularity"], "5m")

    def test_bad_alpaca_file_is_refused(self):
        doc = load_json(ALPACA_FILE)
        doc["bars"][3]["h"] = 1.0
        with self.assertRaises(md.DataError):
            md.normalize_text(json.dumps(doc), "TSLA", "5m")

    def test_many_symbols_in_one_file_need_a_pick(self):
        rows = load_json(ALPACA_FILE)["bars"]
        doc = {"bars": {"A": rows, "B": rows}}
        with self.assertRaises(md.DataError):
            md.normalize_text(json.dumps(doc), None, "5m")
        self.assertIn("chart", json.loads(md.normalize_text(json.dumps(doc), "B", "5m")))

    def test_spark_shape(self):
        with with_keys(), FakeNet(bars_handler):
            s = md.get_alpaca_series("TSLA", "5m", "1d", md.settings(config={}), NOW)
        item = json.loads(md.spark_text([s]))["spark"]["result"][0]
        self.assertEqual(item["symbol"], "TSLA")
        self.assertEqual(len(item["response"][0]["timestamp"]), 16)

    def test_dotted_symbols_use_the_yahoo_dash_in_meta(self):
        s = md.make_series("BRK.B", "5m", [bar(1792416600, 1, 2, 1, 2)], "alpaca", "iex")
        self.assertEqual(md.yahoo_result(s)["meta"]["symbol"], "BRK-B")

    def test_regular_market_time_is_the_end_of_the_last_bar(self):
        s = md.make_series("TSLA", "5m", [bar(1792416600, 1, 2, 1, 2)], "alpaca", "iex", now=NOW)
        self.assertEqual(md.yahoo_result(s, now=NOW)["meta"]["regularMarketTime"], 1792416900)


class Fetch(unittest.TestCase):
    def test_yahoo_mode_uses_the_skills_own_download(self):
        text, src, note = md.fetch_chart_text("TSLA", "5m", "1d", md.settings("yahoo", config={}), lambda: "Y", NOW)
        self.assertEqual((text, src, note), ("Y", "yahoo", None))

    def test_auto_without_keys_is_yahoo_and_says_why(self):
        with without_keys():
            text, src, note = md.fetch_chart_text("TSLA", "5m", "1d", md.settings("auto", config={}), lambda: "Y", NOW)
        self.assertEqual((text, src), ("Y", "yahoo"))
        self.assertIn("no Alpaca keys", note)

    def test_alpaca_mode_returns_a_chart_with_the_previous_close(self):
        with with_keys(), FakeNet(bars_handler):
            text, src, note = md.fetch_chart_text("TSLA", "5m", "1d", md.settings("alpaca", config={}),
                                                  lambda: "Y", NOW)
        meta = json.loads(text)["chart"]["result"][0]["meta"]
        self.assertEqual((src, note, meta["source"], meta["feed"]), ("alpaca", None, "alpaca", "iex"))
        self.assertEqual(meta["previousClose"], 354.65)      # iex's last daily close; the official one is 354.72

    def test_auto_falls_back_to_yahoo_when_alpaca_fails_and_says_so(self):
        with with_keys(), FakeNet(lambda u: http_error(403, '{"message":"nope"}')):
            text, src, note = md.fetch_chart_text("TSLA", "5m", "1d", md.settings("auto", config={}), lambda: "Y", NOW)
        self.assertEqual((text, src), ("Y", "yahoo"))
        self.assertIn("Alpaca failed", note)
        self.assertNotIn(KEY, note)
        self.assertNotIn(SECRET, note)

    def test_alpaca_mode_does_not_fall_back(self):
        with with_keys(), FakeNet(lambda u: http_error(403, '{"message":"nope"}')):
            with self.assertRaises(md.DataError):
                md.fetch_chart_text("TSLA", "5m", "1d", md.settings("alpaca", config={}), lambda: "Y", NOW)

    def test_no_key_ever_appears_in_a_request_url_or_a_result(self):
        with with_keys(), FakeNet(bars_handler) as net:
            text, _, _ = md.fetch_chart_text("TSLA", "5m", "1d", md.settings("alpaca", config={}), lambda: "Y", NOW)
        for req in net.calls:
            self.assertNotIn(KEY, req.full_url)
            self.assertNotIn(SECRET, req.full_url)
        self.assertNotIn(KEY, text)
        self.assertNotIn(SECRET, text)


class Compare(unittest.TestCase):
    def two(self):
        a = md.make_series("TSLA", "5m", [bar(1792416600 + 300 * i, 10, 11, 9, 10 + i * 0.1) for i in range(4)],
                           "alpaca", "iex")
        b = copy.deepcopy(a)
        b["source"], b["feed"] = "yahoo", None
        return a, b

    def test_identical_series_have_no_difference(self):
        a, b = self.two()
        rep = md.compare(a, b)
        self.assertEqual((rep["common"], rep["only_a"], rep["only_b"], rep["max_pct"], rep["warn"]),
                         (4, 0, 0, 0.0, False))
        self.assertEqual((rep["a"], rep["b"]), ("alpaca/iex", "yahoo/None"))

    def test_a_big_difference_warns_and_a_missing_bar_is_counted(self):
        a, b = self.two()
        b["bars"][2]["c"] = b["bars"][2]["c"] * 1.02
        b["bars"].pop(0)
        rep = md.compare(a, b, warn_pct=0.5)
        self.assertTrue(rep["warn"])
        self.assertAlmostEqual(rep["max_pct"], 1.9608, places=3)      # (10.2 - 10.404) / 10.404
        self.assertEqual((rep["common"], rep["only_a"], rep["only_b"]), (3, 1, 0))
        self.assertIn("IEX is one exchange", rep["note"])

    def test_only_the_same_interval_is_comparable(self):
        a, b = self.two()
        b["interval"] = "1m"
        with self.assertRaises(md.DataError):
            md.compare(a, b)


class Cli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = md.main(argv + ["--config", os.path.join(FIX, "nope.json")])
        return code, out.getvalue(), err.getvalue()

    def test_check_never_prints_a_key(self):
        with with_keys():
            code, out, err = self.run_cli(["check"])
        self.assertEqual(code, 0)
        self.assertIn("set", out)
        self.assertNotIn(KEY, out + err)
        self.assertNotIn(SECRET, out + err)

    def test_alpaca_mode_without_keys_fails_plainly(self):
        with without_keys():
            code, out, err = self.run_cli(["bars", "TSLA", "--source", "alpaca"])
        self.assertEqual(code, 1)
        self.assertIn("not set", err)

    def test_bars_offline_from_an_alpaca_file(self):
        code, out, err = self.run_cli(["bars", "TSLA", "--offline", ALPACA_FILE, "--interval", "5m"])
        self.assertEqual(code, 0, err)
        self.assertIn("TSLA 5m bars from alpaca/file: 16 bars, status OK", out)

    def test_compare_offline_alpaca_against_yahoo(self):
        code, out, err = self.run_cli(["compare", "TSLA", "--alpaca-file", ALPACA_FILE, "--yahoo-file", YAHOO_FILE])
        self.assertEqual(code, 0, err)
        self.assertIn("alpaca/file against yahoo/None", out)
        self.assertIn("16 in common", out)
        self.assertNotIn("WARNING", out)

    def test_compare_json(self):
        code, out, _ = self.run_cli(["compare", "TSLA", "--alpaca-file", ALPACA_FILE,
                                     "--yahoo-file", YAHOO_FILE, "--json"])
        rep = json.loads(out)
        self.assertEqual((code, rep["common"], rep["warn"]), (0, 16, False))
        self.assertTrue(0 < rep["max_pct"] < 0.5, rep["max_pct"])     # real iex vs Yahoo: 0.2454 %


class EntrySkill(unittest.TestCase):
    """trader-entry reads Alpaca bars through trader-data."""

    def run_entry(self, argv, mod, handler=None):
        out, err = io.StringIO(), io.StringIO()
        net = FakeNet(handler or bars_handler, mod)
        with mock.patch.object(entry, "_marketdata", return_value=mod), net, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = entry.main(argv + ["--config", os.path.join(FIX, "nope.json")])
        return code, out.getvalue(), err.getvalue(), net

    def fresh(self):
        return load("trader-data", "marketdata")

    def test_alpaca_live_path_triggers_at_the_reels_price(self):
        with with_keys():
            code, out, err, net = self.run_entry(
                ["check", "TSLA", "--now", "2026-10-19 10:15", "--source", "alpaca", "--json"], self.fresh())
        res = json.loads(out)
        self.assertEqual((code, res["status"], res["trigger"]["price"]), (0, "triggered", 363.96))   # real iex bars; Yahoo's gave 364.18
        self.assertEqual((res["source"], res["feed"]), ("alpaca", "iex"))
        self.assertTrue(net.calls)

    def test_offline_alpaca_file_gives_a_close_answer_to_the_yahoo_fixture(self):
        out = []
        for path in (ALPACA_FILE, YAHOO_FILE):
            o, e = io.StringIO(), io.StringIO()
            with mock.patch.object(entry, "_marketdata", return_value=self.fresh()), \
                    contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
                entry.main(["check", "TSLA", "--now", "2026-10-19 10:15", "--offline", path, "--json",
                            "--config", os.path.join(FIX, "nope.json")])
            out.append(json.loads(o.getvalue()))
        for a, b in ((out[0]["trigger"]["price"], out[1]["trigger"]["price"]),
                     (out[0]["opening_range"]["high"], out[1]["opening_range"]["high"])):
            self.assertLess(abs(a - b) / b * 100, 0.5)
        self.assertEqual((out[0]["source"], out[1]["source"]), ("alpaca", "yahoo"))

    def test_stale_alpaca_data_never_triggers_an_entry(self):
        late = NOW + 7200       # 12:50: the last bar is still 10:45
        mod = self.fresh()
        with with_keys(), FakeNet(bars_handler, mod), mock.patch("time.time", return_value=late):
            data = {"md": mod, "st": mod.settings("alpaca", config={})}
            import datetime
            day = datetime.date(2026, 10, 19)
            chart = entry.get_chart("TSLA", "5m", day, None, day, data=data)
        self.assertTrue(chart["stale"])
        res = entry.evaluate(chart, entry.utc_of(late))
        self.assertEqual(res["status"], "waiting")
        self.assertTrue(res["data_stale"])
        self.assertIn("stale", res["reason"])

    def test_auto_falls_back_to_yahoo_and_says_so_on_stderr(self):
        with with_keys(), mock.patch.object(entry, "yahoo_get", return_value=read(YAHOO_FILE)):
            code, out, err, net = self.run_entry(
                ["check", "TSLA", "--now", "2026-10-19 10:15", "--json"], self.fresh(),
                lambda u: http_error(403, '{"message":"nope"}'))
        res = json.loads(out)
        self.assertEqual((res["source"], res["status"]), ("yahoo", "triggered"))
        self.assertIn("Alpaca failed", err)
        self.assertNotIn(KEY, out + err)
        self.assertNotIn(SECRET, out + err)

    def test_yahoo_source_never_touches_alpaca(self):
        with with_keys(), mock.patch.object(entry, "yahoo_get", return_value=read(YAHOO_FILE)):
            code, out, err, net = self.run_entry(
                ["check", "TSLA", "--now", "2026-10-19 10:15", "--source", "yahoo", "--json"], self.fresh())
        self.assertEqual(net.calls, [])
        self.assertEqual(json.loads(out)["source"], "yahoo")

    def test_alpaca_source_without_keys_is_a_plain_error(self):
        with without_keys():
            code, out, err, net = self.run_entry(
                ["check", "TSLA", "--now", "2026-10-19 10:15", "--source", "alpaca"], self.fresh())
        self.assertEqual(code, 1)
        self.assertIn("not set", err)

    def test_entry_file_records_source_and_feed(self):
        chart = entry.parse_chart(md.normalize_text(read(ALPACA_FILE), "TSLA", "5m"), "TSLA")
        chart.update(source="alpaca", feed="iex", stale=None)
        doc = entry.entry_doc(entry.evaluate(chart, entry.utc_of(NOW)), entry.utc_of(NOW))
        self.assertEqual((doc["source"], doc["feed"]), ("alpaca", "iex"))


class ExitSkill(unittest.TestCase):
    """trader-exit takes the bars for an ATR stop through trader-data."""

    def setUp(self):
        import datetime
        self.exitp = load("trader-exit", "exit")
        self.day = datetime.date(2026, 10, 19)
        self.now = self.exitp.parse_now("2026-10-19 10:50")

    def test_atr_from_alpaca_bars_is_close_to_yahoos(self):
        data = self.exitp.make_data(None, {})
        a = self.exitp.load_chart("TSLA", "5m", self.day, ALPACA_FILE, data)
        y = self.exitp.load_chart("TSLA", "5m", self.day, YAHOO_FILE, None)
        self.assertEqual((a["source"], y["source"]), ("alpaca", "yahoo"))
        atr_a, n_a = self.exitp.atr_of(self.exitp.session_bars(a, self.day, "5m", None, self.now))
        atr_y, n_y = self.exitp.atr_of(self.exitp.session_bars(y, self.day, "5m", None, self.now))
        self.assertEqual(n_a, n_y)
        self.assertLess(abs(atr_a - atr_y) / atr_y * 100, 10)     # real iex 1.879 against Yahoo 1.966 (4.4 %)

    def test_alpaca_source_without_keys_is_a_plain_error(self):
        out, err = io.StringIO(), io.StringIO()
        with without_keys(), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.exitp.main(["plan", "--symbol", "TSLA", "--entry", "364.18", "--stop", "atr:1.5",
                                    "--date", "2026-10-19", "--time", "10:15 AM", "--interval", "5m",
                                    "--now", "2026-10-19 10:50", "--source", "alpaca",
                                    "--config", os.path.join(FIX, "nope.json")])
        self.assertEqual(code, 1)
        self.assertIn("not set", err.getvalue())


class TimeMachineSkill(unittest.TestCase):
    """trader-timemachine replays 60 days of Alpaca bars through trader-data."""

    @classmethod
    def setUpClass(cls):
        import gzip
        cls.tm = load("trader-timemachine", "timemachine")
        # Real Alpaca iex capture, as returned: 60 sessions of TSLA 5-minute bars, 2026-07-27 to 2026-10-19
        # 10:45 ET. It still holds the pre-market and after-hours bars that iex sends (180 of 4,798).
        path = os.path.join(FIX, "trader-timemachine", "alpaca-TSLA-60d5m.json.gz")
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            cls.sixty = fh.read()

    def handler(self, url):
        if query_of(url).get("timeframe") == "1Day":
            return bars_handler(url)
        return self.sixty

    def run_tm(self, extra):
        mod = load("trader-data", "marketdata")
        argv = ["run", "--symbol", "tsla", "--date", "2026-10-19", "--entry", "364.18", "--stop", "358.32",
                "--target", "370.04", "--entry-time", "10:15 AM", "--now", "2026-10-19 10:50", "--replays", "2000",
                "--config", os.path.join(FIX, "nope.json")] + extra
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(self.tm, "_marketdata", return_value=mod), FakeNet(self.handler, mod), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.tm.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_alpaca_run_declares_its_source_and_feed(self):
        with with_keys():
            code, out, err = self.run_tm(["--source", "alpaca", "--json"])
        self.assertEqual(code, 0, err)
        doc = json.loads(out)
        self.assertEqual((doc["source"], doc["feed"]), ("alpaca", "iex"))
        self.assertGreater(doc["mc"]["p_target"], 0.15)
        self.assertLess(doc["mc"]["p_target"], 0.45)
        self.assertEqual((doc["mc"]["pool_sessions"], doc["mc"]["pool_from"], doc["mc"]["pool_to"]),
                         (59, "2026-07-27", "2026-10-16"))     # pre-market and after-hours bars are left out

    def test_real_iex_odds_match_yahoos_on_the_same_60_sessions(self):
        """Measured: p_target 0.300 against 0.299, p_stop 0.246 against 0.2455, same 59 sessions."""
        path = os.path.join(FIX, "trader-timemachine", "TSLA-60d5m.json.gz")
        with without_keys():
            code, out, err = self.run_tm(["--offline", path, "--json"])
            self.assertEqual(code, 0, err)
            yahoo = json.loads(out)["mc"]
        with with_keys():
            code, out, err = self.run_tm(["--source", "alpaca", "--json"])
        self.assertEqual(code, 0, err)
        alp = json.loads(out)["mc"]
        self.assertEqual((alp["pool_sessions"], yahoo["pool_sessions"]), (59, 59))
        for k in ("p_target", "p_stop", "p_green"):
            self.assertAlmostEqual(alp[k], yahoo[k], delta=0.02, msg=k)
        self.assertLess(abs(alp["median_close"] - yahoo["median_close"]), 0.5)

    def test_the_report_says_which_data_it_used(self):
        with with_keys():
            code, out, err = self.run_tm(["--source", "alpaca"])
        self.assertEqual(code, 0, err)
        self.assertIn("Data: Alpaca iex feed", out)

    def test_yahoo_report_is_unchanged(self):
        path = os.path.join(FIX, "trader-timemachine", "TSLA-60d5m.json.gz")
        with without_keys():
            code, out, err = self.run_tm(["--offline", path])
        self.assertEqual(code, 0, err)
        self.assertNotIn("Data: Alpaca", out)

    def test_an_alpaca_file_works_offline(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "TSLA-60d5m.json")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(self.sixty)
            with without_keys():
                code, out, err = self.run_tm(["--offline", p, "--json"])
        self.assertEqual(code, 0, err)
        doc = json.loads(out)
        self.assertEqual(doc["source"], "offline")
        self.assertEqual(doc["mc"]["pool_sessions"], 59)


class AlertsSkill(unittest.TestCase):
    """trader-alerts takes quotes from Alpaca through trader-data; STALE data never rings."""

    def fresh(self):
        mod = load("trader-data", "marketdata")
        return mod, {"md": mod, "st": mod.settings("alpaca", config={})}

    def test_alpaca_quote_has_price_range_prev_close_and_source(self):
        mod, data = self.fresh()
        with with_keys(), FakeNet(bars_handler, mod):
            q, errors = alerts.get_quotes(["TSLA"], "alpaca", pause=0, data=data, now=NOW)
        self.assertEqual(errors, [])
        t = q["TSLA"]
        self.assertEqual((t["source"], t["feed"], t["prev_close"]), ("alpaca", "iex", 354.65))
        self.assertGreater(t["high"], t["low"])
        self.assertGreaterEqual(t["high"], t["price"])

    def test_real_iex_quotes_for_six_symbols(self):
        """The real capture of 2026-10-19 at 10:45: price, session range and previous close per symbol."""
        mod, data = self.fresh()
        syms = ["TSLA", "AAPL", "AXP", "BAC", "GOOGL", "KO"]
        with with_keys(), FakeNet(bars_handler, mod) as net:
            q, errors = alerts.get_quotes(syms, "alpaca", pause=0, data=data, now=NOW)
        self.assertEqual(errors, [])
        got = dict((s, (q[s]["price"], q[s]["high"], q[s]["low"], q[s]["prev_close"])) for s in syms)
        self.assertEqual(got, {"TSLA": (365.78, 367.5, 354.76, 354.65), "AAPL": (343.87, 346.0, 340.13, 343.39),
                               "AXP": (312.68, 312.945, 311.47, 313.62), "BAC": (51.1, 51.52, 51.02, 51.225),
                               "GOOGL": (345.09, 346.23, 341.9, 340.625), "KO": (93.81, 93.985, 92.75, 93.86)})
        self.assertEqual(set(q[s]["source"] for s in syms), {"alpaca"})
        self.assertEqual(len(net.calls), 2 * len(syms))     # one 5-minute and one daily request per symbol

    def test_real_iex_quotes_drive_a_pct_move_alert(self):
        mod, data = self.fresh()
        with with_keys(), FakeNet(bars_handler, mod):
            q, errors = alerts.get_quotes(["TSLA", "GOOGL", "KO"], "alpaca", pause=0, data=data, now=NOW)
        now = alerts.parse_now("2026-10-19 10:50")
        status = alerts.market_status(now)
        rules = [{"id": "tsla-3", "symbol": "TSLA", "type": "pct_move", "pct": 3},
                 {"id": "googl-1", "symbol": "GOOGL", "type": "pct_move", "pct": 1, "direction": "up"},
                 {"id": "ko-1", "symbol": "KO", "type": "pct_move", "pct": 1}]
        rings, _ = alerts.evaluate(rules, q, status, {}, now)
        self.assertEqual(sorted(r["id"] for r in rings), ["googl-1", "tsla-3"])      # KO moved -0.05%
        tsla = [r for r in rings if r["id"] == "tsla-3"][0]
        self.assertIn("TSLA moved +3.14% to $365.78 (from $354.65)", tsla["message"])

    def test_a_stale_quote_is_an_error_not_a_quote(self):
        mod, data = self.fresh()
        with with_keys(), FakeNet(bars_handler, mod):
            q, errors = alerts.get_quotes(["TSLA"], "alpaca", pause=0, data=data, now=NOW + 7200)
        self.assertEqual(q, {})
        self.assertIn("STALE", errors[0])

    def test_a_stale_quote_rings_nothing(self):
        mod, data = self.fresh()
        with with_keys(), FakeNet(bars_handler, mod):
            q, errors = alerts.get_quotes(["TSLA"], "alpaca", pause=0, data=data, now=NOW + 7200)
        rules = [{"id": "tsla-stop", "symbol": "TSLA", "type": "below", "price": 1000.0}]
        status = alerts.market_status(alerts.parse_now("2026-10-19 12:50"))
        rings, _ = alerts.evaluate(rules, q, status, {}, alerts.parse_now("2026-10-19 12:50"))
        self.assertEqual(rings, [])

    def test_auto_falls_back_to_yahoo_and_says_so_on_stderr(self):
        mod = load("trader-data", "marketdata")
        data = {"md": mod, "st": mod.settings("auto", config={})}
        yahoo = read(os.path.join(FIX, "trader-alerts", "yahoo-TSLA.json"))
        err = io.StringIO()
        with with_keys(), FakeNet(lambda u: http_error(403, '{"message":"nope"}'), mod), \
                mock.patch.object(alerts, "fetch_yahoo", return_value=yahoo), contextlib.redirect_stderr(err):
            q, errors = alerts.get_quotes(["TSLA"], "auto", pause=0, data=data, now=NOW)
        self.assertEqual((errors, q["TSLA"]["source"]), ([], "yahoo"))
        self.assertIn("Alpaca failed", err.getvalue())
        self.assertNotIn(KEY + SECRET, err.getvalue())

    def test_yahoo_source_never_touches_alpaca(self):
        mod = load("trader-data", "marketdata")
        data = {"md": mod, "st": mod.settings("yahoo", config={})}
        yahoo = read(os.path.join(FIX, "trader-alerts", "yahoo-TSLA.json"))
        with with_keys(), FakeNet(bars_handler, mod) as net, mock.patch.object(alerts, "fetch_yahoo", return_value=yahoo):
            q, errors = alerts.get_quotes(["TSLA"], "yahoo", pause=0, data=data, now=NOW)
        self.assertEqual(net.calls, [])
        self.assertEqual(q["TSLA"]["source"], "yahoo")

    def test_alpaca_without_keys_is_a_plain_error(self):
        mod, data = self.fresh()
        with without_keys():
            q, errors = alerts.get_quotes(["TSLA"], "alpaca", pause=0, data=data, now=NOW)
        self.assertEqual(q, {})
        self.assertIn("not set", errors[0])

    def test_an_alpaca_file_works_offline(self):
        import shutil
        import tempfile
        mod, data = self.fresh()
        with tempfile.TemporaryDirectory() as d:
            shutil.copy(ALPACA_FILE, os.path.join(d, "alpaca-TSLA.json"))
            q, errors = alerts.get_quotes(["TSLA"], "alpaca", offline=d, data=data)
        self.assertEqual(errors, [])
        self.assertEqual(q["TSLA"]["source"], "alpaca")

    def test_keyless_default_leaves_the_old_yahoo_path_alone(self):
        q, errors = alerts.get_quotes(["TSLA"], offline=os.path.join(FIX, "trader-alerts"))
        self.assertEqual((errors, q["TSLA"]["source"]), ([], "yahoo"))


class NewsSkill(unittest.TestCase):
    """trader-news reads today's move from Alpaca through trader-data."""

    def setUp(self):
        self.mod = load("trader-data", "marketdata")
        self.data = {"md": self.mod, "st": self.mod.settings("alpaca", config={})}

    def test_the_move_comes_from_alpaca(self):
        errors = []
        with with_keys(), FakeNet(bars_handler, self.mod):
            moves = news.collect_moves(news.Fetcher(), {"TSLA": None}, errors, self.data, NOW)
        self.assertEqual(errors, [])
        m = moves[0]
        self.assertEqual((m["source"], m["feed"], m["prev_close"]), ("alpaca", "iex", 354.65))
        self.assertIn("[Alpaca iex]", news.render_moves(moves)[0])

    def test_real_iex_moves_for_three_symbols(self):
        """Real capture of 2026-10-19 at 10:45: TSLA and GOOGL are moving, KO is not."""
        errors = []
        with with_keys(), FakeNet(bars_handler, self.mod):
            moves = news.collect_moves(news.Fetcher(), {"TSLA": None, "GOOGL": None, "KO": None}, errors,
                                       self.data, NOW)
        self.assertEqual(errors, [])
        got = dict((m["ticker"], (m["price"], m["prev_close"], round(m["pct"], 2))) for m in moves)
        # trader-news keeps prices to two decimals: GOOGL's real previous close is 340.625
        self.assertEqual(got, {"GOOGL": (345.09, 340.62, 1.31), "KO": (93.81, 93.86, -0.05),
                               "TSLA": (365.78, 354.65, 3.14)})
        lines = dict((l.split()[0], l) for l in news.render_moves(moves))
        self.assertIn("MOVING", lines["TSLA"])
        self.assertNotIn("MOVING", lines["KO"])
        self.assertTrue(all("[Alpaca iex]" in l for l in lines.values()))

    def test_stale_bars_show_no_move(self):
        errors = []
        with with_keys(), FakeNet(bars_handler, self.mod):
            moves = news.collect_moves(news.Fetcher(), {"TSLA": None}, errors, self.data, NOW + 7200)
        self.assertEqual(moves, [])
        self.assertIn("STALE", errors[0])

    def test_without_data_the_yahoo_path_is_unchanged(self):
        errors = []
        moves = news.collect_moves(news.Fetcher(offline=os.path.join(FIX, "trader-news")), {"TSLA": None}, errors)
        self.assertEqual(moves[0]["source"], "yahoo")
        self.assertNotIn("[Alpaca", news.render_moves(moves)[0])

    def test_alpaca_failure_in_auto_falls_back_to_yahoo(self):
        data = {"md": self.mod, "st": self.mod.settings("auto", config={})}
        yahoo = read(os.path.join(FIX, "trader-news", "chart-TSLA.json")).encode("utf-8")
        err = io.StringIO()
        with with_keys(), FakeNet(lambda u: http_error(403, '{"message":"nope"}'), self.mod), \
                mock.patch.object(news, "_yahoo_chart", return_value=yahoo), contextlib.redirect_stderr(err):
            moves = news.collect_moves(news.Fetcher(), {"TSLA": None}, [], data, NOW)
        self.assertEqual(moves[0]["source"], "yahoo")
        self.assertIn("Alpaca failed", err.getvalue())

    def test_a_broken_config_is_a_news_error_not_a_traceback(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            cfg = os.path.join(d, "config.json")
            with open(cfg, "w", encoding="utf-8") as fh:
                fh.write("{not json")
            with mock.patch.object(news, "_marketdata", return_value=self.mod):
                with self.assertRaises(news.NewsError):
                    news.make_data(None, cfg)


class ScannerSkill(unittest.TestCase):
    """trader-scanner reads many symbols from Alpaca in batches; Alpaca bars carry real highs and lows."""

    def run_scan(self, argv, handler):
        mod = load("trader-data", "marketdata")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(scan, "_marketdata", return_value=mod), FakeNet(handler, mod) as net, \
                mock.patch.object(scan, "SLEEP", lambda s: None), \
                mock.patch.object(scan, "yahoo_get", side_effect=AssertionError("Yahoo must not be called")), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = scan.main(argv + ["--config", os.path.join(FIX, "nope.json"), "--no-write", "--pause", "0"])
        return code, out.getvalue(), err.getvalue(), net

    @staticmethod
    def daily_handler(url):
        import datetime
        days, d = [], datetime.date(2026, 8, 24)
        while len(days) < 40:
            if d.weekday() < 5:
                days.append(d)
            d += datetime.timedelta(days=1)
        rows = {}
        for sym, last in (("AAA", 12.0), ("BBB", 10.0)):
            rows[sym] = [{"t": "%sT04:00:00Z" % day.isoformat(), "o": 10.0, "h": 10.5 if i < len(days) - 1 else last + 0.5,
                          "l": 9.5, "c": last if i == len(days) - 1 else 10.0, "v": 100000}
                         for i, day in enumerate(days)]
        return json.dumps({"bars": rows, "next_page_token": None})

    def test_daily_scan_from_alpaca_finds_the_breakout_and_records_the_source(self):
        with with_keys():
            code, out, err, net = self.run_scan(
                ["daily", "--symbols", "AAA,BBB", "--now", "2026-10-19 08:00", "--source", "alpaca", "--json"],
                self.daily_handler)
        doc = json.loads(out)
        self.assertEqual((doc["source"], doc["feed"]), ("alpaca", "iex"))
        self.assertEqual([h["symbol"] for h in doc["hits"]], ["AAA"])
        self.assertIn("breakout_20d", doc["hits"][0]["setups"])
        self.assertEqual(len(net.calls), 1)     # two symbols, one request
        self.assertEqual(doc["filters"]["min_volume"], int(scan.DAILY_MIN_VOLUME * scan.IEX_VOLUME_SHARE))

    def test_an_explicit_volume_floor_is_kept(self):
        with with_keys():
            code, out, err, net = self.run_scan(
                ["daily", "--symbols", "AAA,BBB", "--now", "2026-10-19 08:00", "--source", "alpaca", "--json",
                 "--min-volume", "1000000"], self.daily_handler)
        doc = json.loads(out)
        self.assertEqual((doc["filters"]["min_volume"], doc["scanned"]), (1000000, 0))

    def test_orb_from_alpaca_needs_no_stage_two(self):
        with with_keys():
            code, out, err, net = self.run_scan(
                ["orb", "--symbols", "TSLA", "--now", "2026-10-19 10:15", "--source", "alpaca", "--json",
                 "--min-price", "0"], lambda u: read(MULTI_FILE))
        doc = json.loads(out)
        self.assertEqual((doc["source"], doc["feed"]), ("alpaca", "iex"))
        self.assertEqual([h["symbol"] for h in doc["hits"]], ["TSLA"])
        self.assertEqual(doc["unconfirmed"], 0)

    def test_alpaca_source_without_keys_is_a_plain_error(self):
        with without_keys():
            code, out, err, net = self.run_scan(
                ["daily", "--symbols", "AAA", "--now", "2026-10-19 08:00", "--source", "alpaca"], self.daily_handler)
        self.assertEqual(code, 1)
        self.assertIn("not set", err)

    def test_auto_with_alpaca_down_falls_back_to_yahoo(self):
        mod = load("trader-data", "marketdata")
        spark = read(os.path.join(FIX, "trader-scanner", "daily-spark-2026-10-19.json"))
        err = io.StringIO()
        out = io.StringIO()
        with with_keys(), mock.patch.object(scan, "_marketdata", return_value=mod), \
                FakeNet(lambda u: http_error(403, '{"message":"nope"}'), mod), \
                mock.patch.object(scan, "yahoo_get", return_value=spark), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = scan.main(["daily", "--symbols", "TSLA", "--now", "2026-10-19 08:00", "--json", "--no-write",
                              "--config", os.path.join(FIX, "nope.json"), "--pause", "0"])
        self.assertEqual(json.loads(out.getvalue())["source"], "yahoo")
        self.assertIn("Alpaca failed", err.getvalue())

    def test_an_offline_alpaca_file_is_read_and_labelled(self):
        data, errors = scan.load_offline(MULTI_FILE)
        self.assertEqual(errors, {})
        self.assertEqual(scan.data_label(data), ("alpaca", "file"))
        self.assertEqual(data["TSLA"]["meta"]["source"], "alpaca")

    def test_offline_yahoo_files_still_say_yahoo(self):
        data, errors = scan.load_offline(os.path.join(FIX, "trader-scanner", "daily-spark-2026-10-19.json"))
        self.assertEqual(scan.data_label(data), ("yahoo", None))

    # Real Alpaca iex captures of 2026-10-19 (see the README in the fixtures folder): the same 234
    # symbols as the Yahoo bundle wall5m-2026-10-19.json.gz, taken from Alpaca's bars endpoint.
    REAL_5M = os.path.join(FIX, "trader-scanner", "alpaca-wall5m-2026-10-19.json.gz")
    REAL_DAILY = os.path.join(FIX, "trader-scanner", "alpaca-daily-2026-10-19.json.gz")
    YAHOO_DAILY = os.path.join(FIX, "trader-scanner", "daily-spark-2026-10-19.json")

    def run_offline(self, argv):
        code, out, err, net = self.run_scan(argv, lambda u: self.fail("offline files must not use the network"))
        self.assertEqual((code, net.calls), (0, []), err)
        return json.loads(out)

    def test_real_iex_orb_scan_of_oct_19_drops_thin_stocks(self):
        """Yahoo's bundle gives 231 usable, 95 candidates and 42 hits; iex misses bars of thin stocks."""
        doc = self.run_offline(["orb", "--offline", self.REAL_5M, "--now", "2026-10-19 10:15", "--min-price", "0",
                                "--json"])
        self.assertEqual(doc["counts"], {"requested": 231, "fetched": 231, "unusable": 17, "illiquid": 0,
                                         "scanned": 214, "candidates": 88, "confirmed": 88, "unconfirmed": 0,
                                         "hits": 50})
        tsla = [h for h in doc["hits"] if h["symbol"] == "TSLA"]
        self.assertEqual([(h["price"], h["or_high"], h["or_low"]) for h in tsla], [(363.96, 362.13, 354.76)])

    def test_real_iex_daily_scan_has_the_last_close_and_volume(self):
        doc = self.run_offline(["daily", "--offline", self.REAL_DAILY, "--now", "2026-10-19 08:00",
                                "--min-volume", "25000", "--json"])
        self.assertEqual(doc["counts"], {"requested": 233, "fetched": 233, "illiquid": 11, "short": 0,
                                         "scanned": 222, "hits": 71})
        self.assertEqual(doc["as_of"], "2026-10-16 close")

    def test_an_offline_alpaca_daily_series_carries_its_last_volume(self):
        """Without it every symbol is taken as illiquid: the live path sets it, so must the offline one."""
        data, errors = scan.load_offline(self.REAL_DAILY)
        aapl = data["AAPL"]
        self.assertEqual(aapl["meta"]["regularMarketVolume"], aapl["v"][-1])
        self.assertGreater(aapl["meta"]["regularMarketVolume"], 0)

    def test_real_iex_daily_hits_agree_with_yahoos_on_the_shared_symbols(self):
        alp = self.run_offline(["daily", "--offline", self.REAL_DAILY, "--now", "2026-10-19 08:00",
                                "--min-volume", "25000", "--json"])
        yah = self.run_offline(["daily", "--offline", self.YAHOO_DAILY, "--now", "2026-10-19 08:00", "--json"])
        mine = dict((h["symbol"], h["setups"]) for h in alp["hits"])
        theirs = dict((h["symbol"], h["setups"]) for h in yah["hits"])
        self.assertEqual(len(theirs), 7)
        for sym, setups in theirs.items():
            self.assertEqual(mine.get(sym), setups, sym)


if __name__ == "__main__":
    unittest.main()
