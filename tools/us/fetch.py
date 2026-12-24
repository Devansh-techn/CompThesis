"""Step 1 for US companies. The SEC's list of tickers is ordered by size; the largest Nasdaq and NYSE companies are taken,
their filing details (industry code, year end) fetched from data.sec.gov, and two years of weekly prices from Yahoo.

    python -m tools.us.fetch WORKDIR [N]     WORKDIR holds tickers.json and companyfacts.zip from the SEC
"""
import json
import os
import sys
import time
import urllib.request

SEC_UA = "CompThesis research devansh.singh.compthesis@gmail.com"


def get(url: str, ua: str) -> bytes:
    for k in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ua}), timeout=30).read()
        except Exception as e:                       # noqa: BLE001 - retried, then raised
            if k == 3:
                raise
            time.sleep(2 + 3 * k)


def main() -> None:
    work, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 700
    t = json.load(open(os.path.join(work, "tickers.json")))
    seen, pick = set(), []
    for cik, name, tic, ex in t["data"]:
        if ex in ("Nasdaq", "NYSE") and cik not in seen:
            seen.add(cik)
            pick.append({"cik": cik, "name": name, "ticker": tic, "exchange": ex})
        if len(pick) >= n:
            break
    os.makedirs(os.path.join(work, "sub"), exist_ok=True)
    os.makedirs(os.path.join(work, "px"), exist_ok=True)
    for c in pick:
        p = os.path.join(work, "sub", f"{c['cik']}.json")
        if not os.path.exists(p):
            d = json.loads(get(f"https://data.sec.gov/submissions/CIK{c['cik']:010d}.json", SEC_UA))
            json.dump({k: d.get(k) for k in ("sic", "sicDescription", "fiscalYearEnd", "name", "tickers", "exchanges", "category", "stateOfIncorporation", "entityType")}, open(p, "w"))
            time.sleep(0.12)
    for tic in [c["ticker"] for c in pick] + ["^GSPC"]:
        p = os.path.join(work, "px", tic.replace("^", "_") + ".json")
        if not os.path.exists(p):
            try:
                raw = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{tic.replace('^', '%5E')}?range=2y&interval=1wk&events=div%7Csplit", "Mozilla/5.0")
                open(p, "wb").write(raw)
            except Exception as e:                   # noqa: BLE001
                print("no price", tic, e)
            time.sleep(0.4)
    json.dump(pick, open(os.path.join(work, "pick.json"), "w"))
    print("picked", len(pick))


if __name__ == "__main__":
    main()
