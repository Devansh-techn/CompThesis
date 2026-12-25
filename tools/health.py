"""Is the live site healthy? Standard library only, so it runs anywhere (GitHub Actions, a scheduled check, your own computer).

    python -m tools.health            # quick: site, API, pages, price freshness
    python -m tools.health --deep     # also every value against its price, compared with docs/outliers.json

Prints one line per check and exits 1 if anything failed, so a GitHub workflow running it emails the owner on failure.
"""
import datetime as dt
import json
import sys
import time
import urllib.request

SITE = "https://comp-thesis.vercel.app"
PAGES = ["/", "/api/health", "/api/landing", "/api/universe", "/api/companies/tcs", "/api/companies/hdfc_bank",
         "/api/companies/us-msft", "/api/companies/us-jpm"]
STALE_WEEKDAYS = 2          # prices older than two market days mean the daily job has stopped
FAR = (0.05, 5.0)           # a value this far from the price is looked at by hand
NEW_OUTLIERS = 10           # this many new ones at once points at a data problem, not at markets


def get(path, tries=3):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(SITE + path, headers={"User-Agent": "CompThesis health check (bot)"}), timeout=60) as r:
                return r.status, r.read()
        except Exception as e:                       # a cold start or a blip: try again before calling it down
            err = e
            time.sleep(5 * (k + 1))
    return getattr(err, "code", 0), str(err).encode()


def weekdays_between(a: dt.date, b: dt.date) -> int:
    return sum(1 for i in range(1, (b - a).days + 1) if (a + dt.timedelta(i)).weekday() < 5)


def main(deep: bool) -> int:
    bad = []

    def check(ok, label, detail=""):
        print(("OK   " if ok else "FAIL ") + label + (f": {detail}" if detail else ""))
        if not ok:
            bad.append(label)

    bodies = {}
    for p in PAGES:
        code, body = get(p)
        bodies[p] = body
        check(code == 200, f"GET {p}", f"HTTP {code}")

    try:
        u = json.loads(bodies["/api/universe"])
        rows = [dict(zip(u["cols"], r)) for r in u["rows"]]
        priced = dt.date.fromisoformat(u["date"])
        today = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()
        lag = weekdays_between(priced, today)
        check(lag <= STALE_WEEKDAYS, "Prices are fresh", f"dated {priced}, {lag} market days ago")
        valued = [r for r in rows if r["value"]]
        check(len(rows) > 3000 and len(valued) > 2000, "Coverage", f"{len(rows)} companies, {len(valued)} valued")
        broken = [r["id"] for r in valued if not (r["price"] and r["price"] > 0) or r["value"] != r["value"] or r["value"] <= 0]
        check(not broken, "Every value has a price and is positive", ", ".join(broken[:10]))
        for cid in ("tcs", "us-msft"):
            c = json.loads(bodies[f"/api/companies/{cid}"])["result"]
            check(c.get("value") and c.get("price"), f"{cid} shows a value", f"value {c.get('value')}, price {c.get('price')}")
        if deep:
            far = {r["id"] for r in valued if not FAR[0] < r["value"] / r["price"] < FAR[1]}
            try:
                known = set(json.load(open("docs/outliers.json"))["ids"])
            except FileNotFoundError:
                known = set()
            new = sorted(far - known)
            check(len(new) < NEW_OUTLIERS, "No burst of new extreme values", f"{len(far)} far from price, new: {', '.join(new[:20]) or 'none'}")
    except Exception as e:
        check(False, "Universe readable", repr(e))

    print(f"{'ALL HEALTHY' if not bad else f'{len(bad)} FAILED'} at {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main("--deep" in sys.argv))
