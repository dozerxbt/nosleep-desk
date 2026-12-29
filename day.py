"""Paper trading desk for one agent team. Real one-minute prices, paper money, no keys.

python day.py look ANT
python day.py order ANT long --touches 9:48,9:59 --stop 141.67 --target 143.74
python day.py hold --wait 8
python day.py report
Add --at "2026-12-22 10:03" to replay a past minute (New York time). 10:03 means that candle
has closed, everything after it stays hidden. Delete book.json to start over.

Prices come from Binance futures, which trade around the clock. Where Binance is not available
(the US, for example) the desk uses Yahoo Finance, and then it only works while markets are open.
"""
import argparse, json, time, urllib.parse, urllib.request
from calendar import timegm
from pathlib import Path

NAMES = {"ANT": ("ANTUSDT", "ANT"), "NVDA": ("NVDAUSDT", "NVDA"), "SPCX": ("SPCXUSDT", "SPCX"),
         "TSLA": ("TSLAUSDT", "TSLA"), "GOLD": ("XAUUSDT", "GC=F"), "SILVER": ("XAGUSDT", "SI=F"),
         "OIL": ("CLUSDT", "CL=F"), "NATGAS": ("NATGASUSDT", "NG=F")}
DIGITS = {"SILVER": 3, "NATGAS": 3, "GOLD": 1}
START, LEVERAGE, FEE = 190.0, 1, 0.0004   # fee per side, on the full position
BOOK = Path(__file__).with_name("book.json")
BINANCE = "https://fapi.binance.com/fapi/v1/"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
clock = lambda t: time.strftime("%H:%M", time.gmtime(t))


def get(url, tries=4):
    page = urllib.request.Request(url, headers={"User-Agent": "nosleep-desk"})
    for attempt in range(tries):
        try:
            return json.load(urllib.request.urlopen(page, timeout=15))
        except Exception:
            if attempt == tries - 1: raise
            time.sleep(2)


def shift(t):
    """New York time minus UTC in seconds, for a UTC moment. Summer time: 2nd Sunday of March to 1st of November."""
    year = time.gmtime(t).tm_year
    def sunday(month, n):
        first = timegm((year, month, 1, 0, 0, 0))
        return first + ((6 - time.gmtime(first).tm_wday) % 7 + 7 * (n - 1)) * 86400
    return -14400 if sunday(3, 2) + 25200 <= t < sunday(11, 1) + 21600 else -18000


def utc(t):
    """New York clock seconds back to UTC."""
    return t + 14400 if shift(t + 14400) == -14400 else t + 18000


def binance(name, start, end):
    rows, start = [], start * 1000
    while True:
        part = get(f"{BINANCE}klines?symbol={NAMES[name][0]}&interval=1m&limit=1500&startTime={start}&endTime={end * 1000}")
        rows += [[int(r[0]) // 1000] + [float(v) for v in r[1:5]] for r in part]
        if len(part) < 1500: return rows
        start = int(part[-1][0]) + 60000


def yahoo(name, start, end):
    data = get(f"{YAHOO}{urllib.parse.quote(NAMES[name][1])}?period1={start}&period2={end + 60}"
               "&interval=1m&includePrePost=true")["chart"]["result"][0]
    q = data["indicators"]["quote"][0]
    rows = [[t] + [q[k][i] for k in ("open", "high", "low", "close")] for i, t in enumerate(data.get("timestamp", []))]
    return [r for r in rows if None not in r]


def feed(book):
    """One source per book, so a trade never opens on one exchange and closes on another."""
    if "feed" not in book:
        try:
            get(BINANCE + "ping", 2)
            book["feed"] = "binance"
        except Exception:
            book["feed"] = "yahoo"
    return {"binance": binance, "yahoo": yahoo}[book["feed"]]


def bars(book, name, at=None, since=None):
    """[time, open, high, low, close] for every finished minute, New York time."""
    end = utc(at) if at else int(time.time()) // 60 * 60 - 60
    try:
        rows = feed(book)(name, utc(since) if since else end - 7200, end)
    except Exception:
        raise SystemExit(f"NO PRICES for {name} from {book['feed']}: no answer, or the date is too old")
    if not rows: raise SystemExit(f"NO PRICES for {name} at that time: the market is closed")
    return [[t + shift(t)] + [round(v, 4) for v in row] for t, *row in rows if t <= end]


def session(book, at):
    """Which part of the day it is for US stocks, in Binance's own words."""
    if book["feed"] != "binance": return ""
    now = (utc(at) if at else time.time()) * 1000
    try:
        for s in get(BINANCE + "tradingSchedule", 1)["marketSchedules"]["EQUITY"]["sessions"]:
            if s["startTime"] <= now < s["endTime"]: return f", stocks: {s['type'].replace('_', ' ').lower()}"
    except Exception:
        pass
    return ""


def swings(rows, side):
    """Turning points: lows for a long, highs for a short."""
    p = [-r[3] if side == "long" else r[2] for r in rows]
    return {clock(rows[i][0]): (rows[i][0], abs(p[i])) for i in range(2, len(p) - 2)
            if p[i] == max(p[i - 2:i + 3]) and p[i] > p[i - 2] and p[i] > p[i + 2]}


def order(book, a, at=None):
    if book["open"]: return "REFUSED: a trade is already open"
    rows = bars(book, a.ticker, at)[-90:]
    now, sign = rows[-1][0], 1 if a.side == "long" else -1
    price = round(rows[-1][4], DIGITS.get(a.ticker, 2))
    points = swings(rows, a.side)
    touches = [t.strip().zfill(5) for t in a.touches.split(",")]
    if book["trades"] and now <= book["trades"][-1]["closed"]: return "REFUSED: the last trade was not closed yet at that minute"
    if len(touches) < 2: return "REFUSED: a line needs two touches"
    if any(t not in points for t in touches): return "REFUSED: a touch is not a swing in `look`"
    (t1, p1), (t2, p2) = points[touches[0]], points[touches[-1]]
    if t2 <= t1: return "REFUSED: touches must be in time order"
    line = lambda t: p1 + (p2 - p1) * (t - t1) / (t2 - t1)
    slack = 0.06 * (max(r[2] for r in rows) - min(r[3] for r in rows))
    if any(sign * (r[4] - line(r[0])) < -slack for r in rows if r[0] >= t1): return "REFUSED: price already closed through the line"
    if sign * (line(now) - a.stop) <= 0: return f"REFUSED: the stop must be behind the line ({line(now):.4f})"
    if sign * (price - line(now)) <= 0: return f"REFUSED: the candle closed on the wrong side of the line ({line(now):.4f})"
    if sign * ((rows[-1][3] if sign > 0 else rows[-1][2]) - line(now)) > 3 * slack: return f"REFUSED: price is not back at the line yet ({line(now):.4f})"
    risk, reward = sign * (price - a.stop), sign * (a.target - price)
    if risk <= 0 or round(reward / risk, 2) < 2: return f"REFUSED: target is {reward / risk if risk > 0 else 0:.1f}x the stop, needs 2x"
    book["open"] = dict(ticker=a.ticker, side=a.side, time=now, entry=price, stop=a.stop, target=a.target,
                        qty=round(book["cash"] * LEVERAGE / price, 4))
    return f"FILLED {a.ticker} {a.side} at {price:g}, {clock(now)}. Line {line(now):.4f}, stop {a.stop:g}, target {a.target:g} ({reward / risk:.1f}x)"


def hold(book, at=None):
    o = book["open"]
    if not o: return "No open trade"
    sign, rows = 1 if o["side"] == "long" else -1, bars(book, o["ticker"], at, o["time"])
    for t, first, high, low, close in (r for r in rows if r[0] > o["time"]):
        worst, best = (low, high) if sign > 0 else (high, low)
        if sign * (worst - o["stop"]) <= 0:      # both in one minute counts as a stop
            why, out = "stop", min(first, o["stop"]) if sign > 0 else max(first, o["stop"])
        elif sign * (best - o["target"]) >= 0: why, out = "target", o["target"]
        elif book["feed"] == "yahoo" and clock(t) == "15:55": why, out = "end of day", close
        else: continue
        fee = FEE * o["qty"] * (o["entry"] + out)
        net = round(sign * o["qty"] * (out - o["entry"]) - fee, 2)
        book["cash"] = round(book["cash"] + net, 2)
        book["trades"].append({**o, "exit": out, "closed": t, "why": why, "fee": fee, "net": net, "cash": book["cash"]})
        book["open"] = None
        return f"CLOSED {o['ticker']} {o['side']} at {out:g}, {clock(t)}, {why}. Net {net:+,.2f}, account ${book['cash']:,.2f}"
    return f"STILL OPEN {o['ticker']} {o['side']}, last {rows[-1][4]:g} at {clock(rows[-1][0])}, stop {o['stop']:g}, target {o['target']:g}"


def look(book, name, at=None):
    rows = bars(book, name, at)[-90:]
    text = (f"{name} {rows[-1][4]:g} at {clock(rows[-1][0])} New York{session(book, at)}, "
            f"90 min range {min(r[3] for r in rows):g} to {max(r[2] for r in rows):g}")
    for side, word in (("short", "highs"), ("long", "lows")):
        text += f"\n  swing {word}: " + ", ".join(f"{t} {v:g}" for t, (_, v) in swings(rows, side).items())
    return text


def report(book):
    text = ""
    for t in book["trades"]:
        text += (f"{time.strftime('%Y-%m-%d', time.gmtime(t['time']))} {clock(t['time'])}  {(t['closed'] - t['time']) // 60:4} min  "
                 f"{t['ticker']:6} {t['side']:5}  {t['entry']:g} -> {t['exit']:g}  {t['why']:10}  {t['net']:+10,.2f}  ${t['cash']:,.2f}\n")
    return text + f"{len(book['trades'])} trades, fees ${sum(t['fee'] for t in book['trades']):,.2f}, account ${book['cash']:,.2f}"


def main():
    p = argparse.ArgumentParser(description="Paper trading desk: look, order, hold, report")
    p.add_argument("do", choices=["look", "order", "hold", "report"])
    p.add_argument("ticker", nargs="?", type=str.upper, choices=list(NAMES))
    p.add_argument("side", nargs="?", choices=["long", "short"])
    p.add_argument("--touches"); p.add_argument("--stop", type=float); p.add_argument("--target", type=float)
    p.add_argument("--wait", type=int, default=0, help="minutes: hold keeps checking, look waits first")
    p.add_argument("--at", help='replay, "2026-12-22 10:03"')
    a = p.parse_args()
    if a.do == "look" and not a.ticker or a.do == "order" and None in (a.side, a.touches, a.stop, a.target):
        p.error("look needs a market; order needs market, side, --touches, --stop and --target")
    at = timegm(time.strptime(a.at, "%Y-%m-%d %H:%M")) if a.at else None
    book = json.loads(BOOK.read_text()) if BOOK.exists() else dict(cash=START, open=None, trades=[])
    if a.do == "look":
        time.sleep(60 * a.wait)
        text = look(book, a.ticker, at)
    elif a.do == "report": text = report(book)
    else:
        text = order(book, a, at) if a.do == "order" else hold(book, at)
        while a.do == "hold" and text.startswith("STILL") and a.wait > 0:
            time.sleep(60); a.wait -= 1; text = hold(book, at)
    BOOK.write_text(json.dumps(book, indent=1))
    print(text)


if __name__ == "__main__":
    main()
