"""Companies that trade on the NSE under its "permitted to trade" route: listed on BSE, which keeps their listing and
their results, and admitted to dealings on the NSE's main board without listing there. They file nothing with the NSE,
so their figures will never reach the NSE's files, and the page must not promise that they will.

The NSE named them in two circulars. A company counts only while the NSE's list of equities still dates its start to
the circular's day: one that has listed on the NSE outright since has a later date, and files there.

    python -m tools.universe.ptt          writes data/universe/ptt.json (needs pypdf)
"""
import csv
import io
import json
import os
import re

from .common import OUT, at, get, safe

CIRCULARS = {          # effective day: the circular naming every security admitted that day
    "2026-04-20": "https://nsearchives.nseindia.com/content/circulars/CML73797.pdf",
    "2026-08-17": "https://nsearchives.nseindia.com/content/circulars/CML75748.pdf",
}
ISIN = re.compile(r"IN[E9][A-Z0-9]{9}")


def isins(pdf: bytes) -> set:
    from pypdf import PdfReader
    return set(ISIN.findall("".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)))


def pick(listing_rows, named):
    """{id: {since, url}} for the companies a circular named that still date their NSE start to its day.

    listing_rows: rows of the NSE's list of equities (EQUITY_L.csv); named: {effective day: (url, set of ISINs)}."""
    out = {}
    for r in listing_rows:
        r = {k.strip(): (v or "").strip() for k, v in r.items()}
        for day, (url, codes) in named.items():
            if _issue(r.get("ISIN NUMBER", "")) in {_issue(c) for c in codes} and _iso(r.get("DATE OF LISTING", "")) == day:
                out[safe(r["SYMBOL"]).lower()] = {"since": day, "url": url}
    return dict(sorted(out.items()))


def _issue(isin: str) -> str:
    """The issuer and the kind of security, without the serial and check digits: a split or a change of face value since the
    circular gives the same shares a new ISIN (INE207H01018 became INE207H01026)."""
    return isin[:9]


def _iso(s: str) -> str:
    import datetime as dt
    try:
        return dt.datetime.strptime(s.title(), "%d-%b-%Y").date().isoformat()
    except ValueError:
        return ""


def main() -> None:
    named = {day: (url, isins(get(url))) for day, url in CIRCULARS.items()}
    path = at("companies.csv") if os.path.exists(at("companies.csv")) else at("eq.csv")      # the NSE's EQUITY_L.csv, saved by lists.py
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    out = pick(rows, named)
    with open(os.path.join(OUT, "ptt.json"), "w") as f:
        json.dump(out, f, indent=0, sort_keys=True)
    print("permitted to trade", len(out), {d: sum(1 for x in out.values() if x["since"] == d) for d in CIRCULARS})


if __name__ == "__main__":
    main()
