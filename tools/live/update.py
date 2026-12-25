"""The daily price update, run by .github/workflows/prices.yml after both markets close.

It changes only what the markets moved: each company's last price, its 52-week high and low, and its share count when a
split or bonus has gone ex since the last run. Results, models and rates are untouched. Everything goes into one small
file, data/live/prices.json, which universe.py lays over the stored records; then the search index is rebuilt so the
list, the "growth the price needs" and the comparisons use the new prices.

Sources: the NSE's public daily file (bhavcopy) and its public list of corporate actions; Yahoo Finance's chart for US
companies. If a source refuses, the old prices stay and the run says so; nothing is guessed.

    python -m tools.live.update            today, or the last trading day before it
"""
import csv
import datetime as dt
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(REPO, "data", "live", "prices.json")
NSE = "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{:%Y%m%d}_F_0000.csv.zip"
ACTIONS = "https://www.nseindia.in/api/corporates-corporateActions?index=equities&from_date={:%d-%m-%Y}&to_date={:%d-%m-%Y}"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range=5d&interval=1d&events=split"
UA = "Mozilla/5.0 (X11; Linux x86_64) CompThesis price update"


def get(url, tries=3):
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"}), timeout=40).read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if k == tries - 1:
                raise
        except OSError:
            if k == tries - 1:
                raise
        time.sleep(3 * (k + 1))


def bhavcopy(today):
    """The latest NSE daily file on or before today: {symbol: (close, high, low)}."""
    for back in range(8):
        d = today - dt.timedelta(back)
        if d.weekday() >= 5:
            continue
        z = get(NSE.format(d))
        if z:
            f, px = zipfile.ZipFile(io.BytesIO(z)), {}
            for x in csv.DictReader(io.TextIOWrapper(f.open(f.namelist()[0]), "utf-8")):
                if x["FinInstrmTp"] == "STK" and x["SctySrs"] in ("EQ", "BE", "BZ"):
                    px.setdefault(x["TckrSymb"], (float(x["ClsPric"]), float(x["HghPric"]), float(x["LwPric"])))
            return d, px
    return None, {}


def nse_actions(since, today):
    """Splits and bonuses gone ex after `since`: {symbol: [(date, price factor)]}. A bonus 1:1 or a 2-for-1 split gives 0.5."""
    sys.path.insert(0, REPO)
    from tools.universe.market import ratio
    try:
        rows = json.loads(get(ACTIONS.format(since, today)) or b"[]")
    except Exception as e:                                  # noqa: BLE001 - the run goes on; share counts stay
        print("corporate actions not read:", e)
        return {}
    out = {}
    for a in rows:
        try:
            d = dt.datetime.strptime(a["exDate"].title(), "%d-%b-%Y").date()
        except (ValueError, KeyError):
            continue
        f = ratio(a.get("subject", ""))
        if since < d <= today and f and abs(f - 1) > 1e-6:
            out.setdefault(a["symbol"], []).append((d.isoformat(), f))
    return out


def main() -> None:
    sys.path.insert(0, REPO)
    from compthesis import universe
    today = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today()
    old = json.load(open(OUT)) if os.path.exists(OUT) else {"co": {}}
    co, log = dict(old.get("co", {})), {"in": 0, "us": 0, "splits": []}

    def base(rec):
        o = co.get(rec["id"], {})
        m = rec["m"]
        return {"price": o.get("price", m["price"]), "date": o.get("date", m["date"]), "hi": o.get("hi", m.get("hi")), "lo": o.get("lo", m.get("lo")),
                "shares": o.get("shares", m["shares"])}

    # India
    day, px = bhavcopy(today)
    if day:
        recs = {r["sym"]: r for i in range(universe.SHARDS) for r in universe._load(i, universe.DATA).values() if r.get("m")}
        last = min((dt.date.fromisoformat(base(r)["date"]) for r in recs.values()), default=day - dt.timedelta(7))
        acts = nse_actions(max(last, day - dt.timedelta(60)), day)
        for sym, rec in recs.items():
            if sym not in px:
                continue
            b, (close, hi, lo) = base(rec), px[sym]
            if dt.date.fromisoformat(b["date"]) >= day:
                continue
            for d, f in acts.get(sym, []):
                if d > b["date"]:
                    b["shares"], b["hi"], b["lo"] = b["shares"] / f, (b["hi"] or close) * f, (b["lo"] or close) * f
                    log["splits"].append(f"{sym} {d} x{1 / f:g}")
            co[rec["id"]] = {"price": close, "date": day.isoformat(), "hi": max(b["hi"] or hi, hi), "lo": min(b["lo"] or lo, lo), "shares": round(b["shares"], 6)}
            log["in"] += 1
    else:
        print("no NSE daily file in the last week; Indian prices kept")

    # United States
    for rec in universe.us_records():
        if not rec.get("m"):
            continue
        try:
            r = json.loads(get(YAHOO.format(rec["sym"].replace(".", "-"))))["chart"]["result"][0]
        except Exception as e:                              # noqa: BLE001
            print("no price", rec["sym"], str(e)[:80])
            continue
        meta, b = r["meta"], base(rec)
        d = dt.datetime.utcfromtimestamp(meta["regularMarketTime"]).date().isoformat()
        if d <= b["date"]:
            continue
        for s in (r.get("events", {}).get("splits") or {}).values():
            sd = dt.datetime.utcfromtimestamp(s["date"]).date().isoformat()
            if sd > b["date"]:
                b["shares"] *= s["numerator"] / s["denominator"]
                log["splits"].append(f"{rec['sym']} {sd} {s['numerator']:g}-for-{s['denominator']:g}")
        co[rec["id"]] = {"price": round(meta["regularMarketPrice"], 2), "date": d, "hi": meta.get("fiftyTwoWeekHigh"), "lo": meta.get("fiftyTwoWeekLow"),
                         "shares": round(b["shares"], 6)}
        log["us"] += 1
        time.sleep(0.25)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    dates = {"IN": max((v["date"] for k, v in co.items() if not k.startswith("us-")), default=None),
             "US": max((v["date"] for k, v in co.items() if k.startswith("us-")), default=None)}
    with open(OUT, "w") as f:
        json.dump({"updated": dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ"), "dates": dates, "co": co}, f, separators=(",", ":"), sort_keys=True)
    print(json.dumps(log), dates)


if __name__ == "__main__":
    main()
