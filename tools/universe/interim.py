"""For companies on the NSE's main board with no full year filed there yet (2026 listings and moves from BSE): their latest
half-year or quarter filed with the NSE, so the page can show net worth a share from a real balance sheet.

Only the balance sheet date's figures and the period's own results are kept, as filed. Nothing is annualised: a model
needs a full year, which these companies file with the NSE from May 2027.

    python -m tools.universe.interim          writes data/universe/interim.json
"""
import datetime as dt
import json
import os

from compthesis import universe

from .common import FILES, LISTS, get, get_json
from .xbrl import parse

OUT = os.path.join(universe.DATA, "interim.json")
MONEY_SKIP = ("DateOf", "Description", "Whether", "Nature", "Name", "Type", "Level", "Reporting", "Currency", "Unit", "Symbol", "Scrip", "ISIN", "Class")


def crore(facts):
    out = {}
    for k, v in facts.items():
        if any(s in k for s in MONEY_SKIP):
            continue
        try:
            out[k] = round(float(v) / 1e7, 2)
        except (TypeError, ValueError):
            continue
    return out


def main() -> None:
    want = {r["sym"]: r["id"] for i in range(universe.SHARDS) for r in universe._load(i, universe.DATA).values() if not r["years"]}
    today = dt.date.today()
    f = lambda d: d.strftime("%d-%m-%Y")
    rows, a = [], today - dt.timedelta(days=200)
    while a < today:
        b = min(a + dt.timedelta(days=60), today)
        rows += get_json(f"{LISTS}/integrated-filing-results?index=equities&type=Integrated%20Filing-%20Financials&from_date={f(a)}&to_date={f(b)}&size=20000").get("data", [])
        a = b + dt.timedelta(1)
    pick = {}
    for x in rows:
        s = x.get("symbol")
        if s not in want or not (x.get("xbrl") or "").endswith(".xml"):
            continue
        end = dt.datetime.strptime(x["qe_Date"].title(), "%d-%b-%Y").date().isoformat()
        key = (end, x["consolidated"] == "Consolidated", x.get("seq_Id") or 0)
        if s not in pick or key > pick[s][0]:
            pick[s] = (key, x)
    out, skipped = {}, 0
    for s, ((end, cons, _), x) in sorted(pick.items()):
        url = x["xbrl"] if x["xbrl"].startswith("http") else f"{FILES}/corporate/xbrl/{x['xbrl'].rsplit('/', 1)[-1]}"
        body = get(url)
        if not body:
            skipped += 1
            continue
        c = parse(body)
        bs, pl = crore(c.get("OneI", {})), crore(c.get("FourD") or c.get("OneD") or {})
        per = c.get("FourD") or c.get("OneD") or {}
        if not bs.get("Equity") and not bs.get("EquityAttributableToOwnersOfParent"):
            skipped += 1
            continue
        start = per.get("DateOfStartOfReportingPeriod", "")[:10]
        days = (dt.date.fromisoformat(end) - dt.date.fromisoformat(start)).days + 1 if start else None
        out[want[s]] = {"end": end, "basis": "C" if cons else "S", "days": days, "url": url, "P": pl, "B": bs}
    json.dump(out, open(OUT, "w"), separators=(",", ":"), sort_keys=True)
    print("companies with an interim balance sheet", len(out), "skipped", skipped, "of", len(want))


if __name__ == "__main__":
    main()
