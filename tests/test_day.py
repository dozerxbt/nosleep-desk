import sys, time, unittest
from argparse import Namespace
from calendar import timegm
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import day

T0 = timegm((2026, 12, 22, 10, 0, 0))


def rows():
    """Forty minutes with lows on a flat line at 100: minutes 5, 20 and the last one."""
    out = []
    for i in range(40):
        near = min(abs(i - 5), abs(i - 20), abs(i - 39))
        low = 100 + 0.3 * min(near, 5)
        out.append([T0 + 60 * i, low + 0.3, low + 0.6, low, low + 0.2])
    return out


def book(**k):
    return {**dict(cash=190.0, open=None, trades=[], feed="binance"), **k}


def ask(**k):
    return Namespace(**{**dict(ticker="ANT", side="long", touches="10:05,10:20", stop=99.8, target=101.2), **k})


class Order(unittest.TestCase):
    def send(self, b=None, **k):
        with mock.patch.object(day, "bars", lambda *a, **q: rows()):
            return day.order(b or book(), ask(**k))

    def test_good_order_is_filled(self):
        b = book()
        self.assertTrue(self.send(b).startswith("FILLED ANT long at 100.2"))
        self.assertAlmostEqual(b["open"]["qty"] * 100.2, 190, places=1)

    def test_rules_are_enforced(self):
        for text, k in (("two touches", dict(touches="10:05")), ("not a swing", dict(touches="10:05,10:12")),
                        ("time order", dict(touches="10:20,10:05")), ("behind the line", dict(stop=100.1)),
                        ("needs 2x", dict(target=100.9))):
            self.assertIn(text, self.send(**k))
        self.assertIn("already open", self.send(book(open={"ticker": "ANT"})))


class Hold(unittest.TestCase):
    def close(self, *candles, side="long", feed="binance", start=T0):
        stop, target = (99, 102) if side == "long" else (101, 98)
        b = book(feed=feed, open=dict(ticker="ANT", side=side, time=start, entry=100.0, stop=stop, target=target, qty=1.9))
        with mock.patch.object(day, "bars", lambda *a, **q: [[start + 60 * (i + 1), *c] for i, c in enumerate(candles)]):
            return day.hold(b), b

    def test_target_stop_and_fee(self):
        _, b = self.close([100, 101, 99.5, 101], [101, 102.5, 100.5, 102])
        self.assertEqual((b["trades"][0]["why"], b["cash"]), ("target", round(190 + 3.8 - .0004 * 1.9 * 202, 2)))
        _, b = self.close([100, 101.5, 99.5, 101], side="short")
        self.assertEqual((b["trades"][0]["why"], b["trades"][0]["exit"]), ("stop", 101))

    def test_both_in_one_minute_is_a_stop_and_a_gap_costs_more(self):
        _, b = self.close([100, 103, 98, 101])
        self.assertEqual(b["trades"][0]["why"], "stop")
        _, b = self.close([97, 98, 96, 97])
        self.assertEqual(b["trades"][0]["exit"], 97)

    def test_only_yahoo_closes_at_the_end_of_the_day(self):
        late = timegm((2026, 12, 22, 15, 54, 0))
        self.assertIn("end of day", self.close([100, 100.5, 99.5, 100], feed="yahoo", start=late)[0])
        self.assertIn("STILL OPEN", self.close([100, 100.5, 99.5, 100], start=late)[0])


class Time(unittest.TestCase):
    def test_new_york_clock(self):
        try:
            zone = ZoneInfo("America/New_York")
        except ZoneInfoNotFoundError:
            self.skipTest("no time zone data on this computer")
        from datetime import datetime
        for t in range(timegm((2026, 1, 1, 0, 30, 0)), timegm((2028, 1, 1, 0, 0, 0)), 3600):
            real = datetime.fromtimestamp(t, zone).utcoffset().total_seconds()
            self.assertEqual(day.shift(t), real, time.gmtime(t))
        t = timegm((2026, 7, 1, 12, 0, 0))
        self.assertEqual(day.utc(t + day.shift(t)), t)

    def test_falls_back_to_yahoo_and_stays_there(self):
        b = book(); del b["feed"]
        with mock.patch.object(day, "get", side_effect=OSError):
            self.assertIs(day.feed(b), day.yahoo)
        self.assertIs(day.feed(b), day.yahoo)


class Agents(unittest.TestCase):
    def test_brain_can_call_the_other_four_and_nothing_else(self):
        files = {p.stem: p.read_text(encoding="utf8") for p in (ROOT / ".claude" / "agents").glob("*.md")}
        self.assertEqual(set(files), {"brain", "ticker", "order", "holder", "reporter"})
        self.assertIn("tools: Agent(ticker, order, holder, reporter)", files["brain"])
        for name, text in files.items():
            self.assertIn(f"name: {name}\n", text)
            self.assertIn("model: opus" if name == "brain" else "model: sonnet", text)


if __name__ == "__main__":
    unittest.main()
