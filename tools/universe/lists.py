"""Step 1. Who is listed, how the NSE classes them, and where every set of results since April 2021 is filed."""
import datetime as dt
import json

from .common import DAY, FILES, LISTS, at, get, get_json


def months(a: dt.date, b: dt.date):
    while a <= b:
        n = (a.replace(day=28) + dt.timedelta(days=5)).replace(day=1)
        yield a, min(n - dt.timedelta(days=1), b)
        a = n


def main() -> None:
    for name, url in (("companies.csv", "content/equities/EQUITY_L.csv"), ("industries.csv", "content/indices/ind_niftytotalmarket_list.csv"),
                      ("shares.zip", f"archives/equities/bhavcopy/pr/PR{DAY:%d%m%y}.zip")):
        body = get(f"{FILES}/{url}")
        if not body:
            raise SystemExit(f"The exchange has no {url}")
        open(at(name), "wb").write(body)
    f = lambda d: d.strftime("%d-%m-%Y")
    old, new = [], []
    for a, b in months(dt.date(2021, 4, 1), dt.date(2025, 6, 30)):
        old += get_json(f"{LISTS}/corporates-financial-results?index=equities&period=Annual&from_date={f(a)}&to_date={f(b)}")
    for a, b in months(dt.date(2025, 1, 1), DAY + dt.timedelta(days=1)):
        new += get_json(f"{LISTS}/integrated-filing-results?index=equities&type=Integrated%20Filing-%20Financials&from_date={f(a)}&to_date={f(b)}&size=20000").get("data", [])
    json.dump({"annual": old, "integrated": new}, open(at("index.json"), "w"))
    print("annual results", len(old), "integrated filings", len(new))


if __name__ == "__main__":
    main()
