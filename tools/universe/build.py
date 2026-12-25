"""Step 5. Raw filings and market records -> data/universe: one compact record a company, exactly as filed, in 64 files."""
import collections
import csv
import datetime as dt
import gzip
import json
import math
import os
import re
import statistics

from compthesis.filings import facts
from compthesis.universe import SHARDS, _shard

from .common import OUT, at, safe
from .xbrl import duty, net_of_duty, parse, segments, year

FORM = (("NONINDAS", "old"), ("NBFC", "nbfc"), ("BANKING", "bank"), ("_LI_", "life"), ("_GI_", "general"))
POWERS = (2, 3, 5, 7, -2, -3, -5, -7)                # rupees typed in hundreds, thousands, lakh or crore, or the other way round
SALES = ("RevenueFromOperations", "Income", "Expenses", "InterestEarned", "EmployeeBenefitExpense", "FinanceCosts", "GrossPremiumIncome", "GrossPremiumsWritten")
TOTALS = ("Assets", "Equity", "EquityShareCapital", "CapitalAndLiabilities", "Capital", "CurrentAssets", "EquityAndLiabilities", "SourcesOfFunds")


def form(url: str) -> str:
    name = url.split("/")[-1]
    return next((w for k, w in FORM if k in name), "ordinary")


def tidy(name: str) -> str:
    n = re.sub(r"\s+", " ", name).strip()
    n = re.sub(r"\b(Limited|Ltd\.?|LIMITED|LTD\.?)\s*$", "", n).strip(" ,.")
    if n.isupper() and len(n) > 6:
        n = " ".join(w if len(w) <= 3 and w not in ("AND", "THE", "OF") else w.capitalize() for w in n.split())
    return re.sub(r"(?<=\w )(Of|And|The)(?= )", lambda m: m[0].lower(), n)


def off_by(ratios) -> int:
    """The power of ten that every ratio sits on, when they all sit on one: a filing typed in the wrong unit."""
    r = [math.log10(x) for x in ratios if x and x > 0]
    return next((k for k in POWERS if len(r) > 1 and sum(abs(x - k) < 0.45 for x in r) >= 0.8 * len(r) and abs(statistics.median(r) - k) < 0.35), 0)


def tenfold(a, b) -> int:
    """Ten times off is within what a business can really do in a year, so the share capital has to be off by exactly ten as well."""
    cap = next((b["B"][t] / a["B"][t] for t in ("EquityShareCapital", "Capital", "ShareCapital") if a["B"].get(t) and b["B"].get(t) and b["B"][t] / a["B"][t] > 0), 0)
    k = next((k for k in (1, -1) if cap and abs(math.log10(cap) - k) < 0.001), 0)
    r = [math.log10(b[p][t] / a[p][t]) for p, tags in (("P", SALES), ("B", TOTALS)) for t in tags if a[p].get(t) and b[p].get(t) and b[p][t] / a[p][t] > 0]
    return k if k and len(r) > 5 and sum(abs(x - k) < 0.3 for x in r) >= 0.8 * len(r) else 0


def rescale(y, part: str, k: int) -> None:
    y[part] = {t: round(v * 10 ** k, 4) for t, v in y[part].items()}
    y["unit"] = {**y.get("unit", {}), part: k}


def units(rec) -> None:
    """Put right filings typed in the wrong unit. The latest year is held against the shares the exchange itself lists; each year before it, against the year after."""
    ys, m = rec["years"], rec.get("m")
    if not ys:
        return
    cap = next((ys[-1]["B"][t] for t in ("EquityShareCapital", "Capital", "ShareCapital") if ys[-1]["B"].get(t)), None)
    if m and m.get("shares") and m.get("face") and cap and cap > 0:
        gap = math.log10(m["shares"] * m["face"] / cap)
        k = next((k for k in POWERS if abs(gap - k) < 0.12), 0)
        if k:
            rescale(ys[-1], "B", k)
            rescale(ys[-1], "P", k)
    for a, b in zip(reversed(ys[:-1]), reversed(ys[1:])):
        ten = tenfold(a, b)
        if ten:
            rescale(a, "P", ten)
            rescale(a, "B", ten)
        for part, tags in (("P", SALES), ("B", TOTALS)):
            k = off_by([b[part][t] / a[part][t] for t in tags if a[part].get(t) and b[part].get(t)])
            if k:
                rescale(a, part, k)


def company(sym: str, plan, listing, industry, market, urls):
    rec = {"id": safe(sym).lower(), "sym": sym, "name": tidy(listing["NAME OF COMPANY"]), "industry": industry,
           "listed": dt.datetime.strptime(listing[" DATE OF LISTING"].strip().title(), "%d-%b-%Y").date().isoformat(), "basis": plan["basis"], "kind": None, "years": []}
    got = []
    for end, half in [(e, False) for e in plan["years"]] + ([(plan["q"], True)] if plan["q"] else []):
        key = f"{safe(sym)}__{end}{plan['basis']}{'q' if half else ''}"
        p = at("raw", key + ".xml.gz")
        if os.path.exists(p):
            c = parse(gzip.open(p).read())
            got.append((end, half, form(urls[key]), c, urls[key]))
    kinds = ["ordinary" if g[2] == "old" else g[2] for g in got if not g[1]][-3:]
    if kinds:
        n = collections.Counter(kinds)
        rec["kind"] = kinds[-1] if n[kinds[-1]] * 2 >= len(kinds) else n.most_common(1)[0][0]
    if rec["kind"] == "ordinary" and kinds:          # some finance companies use the general form without its current and long-term split
        _, last, _, _ = year([g for g in got if not g[1]][-1][3])
        if last.get("Assets") and not any(float(last.get(t) or 0) for t in ("CurrentAssets", "CurrentLiabilities")):
            rec["kind"] = "nbfc"
    for end, half, f, c, url in got:
        if not rec["kind"]:
            break
        P, B, Q, days = year(c)
        pl, bs = facts(rec["kind"], P, B, old=f == "old")
        if f != "old":
            net_of_duty(pl, duty(c, "FourD" if P is c.get("FourD") else "OneD"))
        y = {"end": end, "P": pl, "B": bs, "url": url.split("/corporate/")[-1], "days": days, "aud": (P.get("WhetherResultsAreAuditedOrUnaudited") or Q.get("WhetherResultsAreAuditedOrUnaudited") or "")[:1]}
        if half:
            rec["half"] = {k: y[k] for k in ("end", "P", "url", "days")}
        else:
            y["seg"] = segments(c)
            rec["years"].append(y)
    for y in rec["years"][:-1]:
        y.pop("seg")                                 # only the last year's split of sales is shown
    if market:
        rec["m"] = market
    units(rec)
    return rec


def main() -> None:
    plan, urls, mk = (json.load(open(at(n))) for n in ("plan.json", "urls.json", "market.json"))
    ind = {r["Symbol"].strip(): r["Industry"].strip() for r in csv.DictReader(open(at("industries.csv")))}
    shards = collections.defaultdict(dict)
    for r in csv.DictReader(open(at("companies.csv"), encoding="utf-8-sig")):
        s = r["SYMBOL"].strip()
        rec = company(s, plan[s], r, ind.get(s), mk["co"].get(s), urls)
        shards[_shard(rec["id"])][rec["id"]] = rec
    os.makedirs(OUT, exist_ok=True)
    size = 0
    for i in range(SHARDS):
        z = gzip.compress(json.dumps(shards[i], ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0)
        size += len(z)
        with open(os.path.join(OUT, f"{i:02d}.json.gz"), "wb") as f:
            f.write(z)
    json.dump({k: mk[k] for k in ("weeks", "nifty", "last")}, open(os.path.join(OUT, "market.json"), "w"))
    every = [r for x in shards.values() for r in x.values()]
    print("companies", len(every), "with results", sum(bool(r["years"]) for r in every), f"{size / 1e6:.1f} MB", "wrong units put right:", [(r["sym"], y["end"][:4]) for r in every for y in r["years"] if y.get("unit")])


if __name__ == "__main__":
    main()
