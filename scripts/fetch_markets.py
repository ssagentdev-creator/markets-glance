"""Fetch prices for the Markets page and write site/data.json.

Runs in GitHub Actions. Uses Yahoo Finance's public chart endpoint (no key).
Standard library only.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

ASSETS = [
    {"id": "ixic", "sym": "^IXIC", "name": "Nasdaq Composite", "short": "NASDAQ", "unit": "pts", "ccy": "USD", "dp": 2},
    {"id": "gold", "sym": "GC=F", "name": "Gold", "short": "GOLD", "unit": "$/oz", "ccy": "USD", "dp": 1},
    {"id": "sse", "sym": "000001.SS", "name": "Shanghai Composite", "short": "SHANGHAI", "unit": "pts", "ccy": "CNY", "dp": 2},
    {"id": "btc", "sym": "BTC-USD", "name": "Bitcoin", "short": "BTC", "unit": "$", "ccy": "USD", "dp": 0},
    {"id": "nifty", "sym": "^NSEI", "name": "Nifty 50", "short": "NIFTY", "unit": "pts", "ccy": "INR", "dp": 2},
]

HOSTS = ["query1.finance.yahoo.com", "query2.finance.yahoo.com"]
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"


def chart(sym, rng, interval):
    q = urllib.parse.urlencode({"range": rng, "interval": interval, "includePrePost": "false"})
    last_err = None
    for attempt in range(2):
        for host in HOSTS:
            url = f"https://{host}/v8/finance/chart/{urllib.parse.quote(sym)}?{q}"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    res = json.load(r)["chart"]["result"][0]
                return res
            except Exception as e:  # noqa: BLE001
                last_err = e
        time.sleep(3)
    raise RuntimeError(f"{sym} {rng}/{interval}: {last_err}")


def points(res):
    ts = res.get("timestamp") or []
    closes = res["indicators"]["quote"][0].get("close") or []
    return [[t, round(c, 4)] for t, c in zip(ts, closes) if c is not None]


def close_on_or_before(daily, cutoff_ts):
    ref = None
    for t, c in daily:
        if t <= cutoff_ts:
            ref = c
        else:
            break
    return ref


def build(a):
    d = chart(a["sym"], "1y", "1d")
    h = chart(a["sym"], "1mo", "1h")
    meta = d["meta"]
    daily = points(d)
    hourly = points(h)
    if not daily:
        raise RuntimeError(f"{a['sym']}: no daily data")
    price = meta.get("regularMarketPrice") or daily[-1][1]
    last_t = meta.get("regularMarketTime") or daily[-1][0]
    last_dt = datetime.fromtimestamp(last_t, tz=timezone.utc)
    # Previous session close: last daily bar is the current/last session.
    prev = daily[-2][1] if len(daily) >= 2 else None
    ref1w = close_on_or_before(daily, int((last_dt - timedelta(days=7)).timestamp()))
    m = last_dt.month - 1 or 12
    y = last_dt.year - (1 if last_dt.month == 1 else 0)
    try:
        month_ago = last_dt.replace(year=y, month=m)
    except ValueError:
        month_ago = last_dt.replace(year=y, month=m, day=28)
    ref1m = close_on_or_before(daily, int(month_ago.timestamp()))
    closes = [c for _, c in daily]
    # Keep only the last ~35 days of hourly data, and append the live price.
    cut = last_t - 35 * 86400
    hourly = [p for p in hourly if p[0] >= cut]
    if hourly and hourly[-1][0] < last_t:
        hourly.append([last_t, round(price, 4)])
    return {
        **a,
        "price": price,
        "time": last_t,
        "tz": meta.get("exchangeTimezoneName"),
        "refs": {"d1": prev, "w1": ref1w, "m1": ref1m},
        "hi52": max(closes + [price]),
        "lo52": min(closes + [price]),
        "hourly": hourly,
    }


def coinbase_candles(product, gran, start, end):
    """Coinbase Exchange public candles: [time, low, high, open, close, volume], newest first."""
    q = urllib.parse.urlencode({"granularity": gran, "start": datetime.fromtimestamp(start, timezone.utc).isoformat(),
                                "end": datetime.fromtimestamp(end, timezone.utc).isoformat()})
    url = f"https://api.exchange.coinbase.com/products/{product}/candles?{q}"
    req = urllib.request.Request(url, headers={"User-Agent": "markets-glance/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return [[c[0], c[4]] for c in json.load(r)]


def coinbase_series(product, gran, span_s, per_req=290):
    now = int(time.time())
    out, end = [], now
    while end > now - span_s:
        start = max(end - per_req * gran, now - span_s)
        out += coinbase_candles(product, gran, start, end)
        end = start
        time.sleep(0.4)
    return sorted({t: c for t, c in out}.items())


def build_coinbase(a, product):
    hourly = [list(p) for p in coinbase_series(product, 3600, 35 * 86400)]
    daily = [list(p) for p in coinbase_series(product, 86400, 366 * 86400)]
    price, last_t = hourly[-1][1], hourly[-1][0]
    def ago(sec):
        ref = None
        for t, c in hourly:
            if t <= last_t - sec:
                ref = c
        return ref
    last_dt = datetime.fromtimestamp(last_t, tz=timezone.utc)
    m = last_dt.month - 1 or 12
    y = last_dt.year - (1 if last_dt.month == 1 else 0)
    m1 = (last_dt.replace(year=y, month=m, day=min(last_dt.day, 28))).timestamp()
    closes = [c for _, c in daily] + [price]
    return {**a, "price": price, "time": last_t, "tz": "UTC",
            "refs": {"d1": ago(86400), "w1": ago(7 * 86400), "m1": ago(last_t - int(m1))},
            "hi52": max(closes), "lo52": min(closes), "hourly": hourly}


def main(out_path):
    # Last published file (if the workflow fetched it) fills in any asset that fails now.
    previous = {}
    try:
        with open(out_path) as f:
            previous = {x["id"]: x for x in json.load(f).get("assets", [])}
    except Exception:  # noqa: BLE001
        pass
    out = {"generated": int(time.time()), "assets": [], "errors": []}
    for a in ASSETS:
        try:
            out["assets"].append(build_coinbase(a, "BTC-USD") if a["id"] == "btc" else build(a))
        except Exception as e:  # noqa: BLE001
            out["errors"].append(f"{a['short']}: {e}")
            print("WARN", e, file=sys.stderr)
            if a["id"] in previous:
                out["assets"].append({**previous[a["id"]], "stale": True})
    if not out["assets"]:
        print("No data fetched at all.", file=sys.stderr)
    with open(out_path, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"wrote {out_path}: {len(out['assets'])} assets, {len(out['errors'])} errors")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "site/data.json")
