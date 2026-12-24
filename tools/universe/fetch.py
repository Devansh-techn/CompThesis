"""Step 2. Choose five years of annual results and the latest half-year for each company, and download them. Safe to stop and run again."""
import collections
import csv
import datetime as dt
import gzip
import json
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor

from .common import DAY, at, get, safe
from .xbrl import parse, year


def plan():
    d = json.load(open(at("index.json")))
    iso = lambda s: dt.datetime.strptime(s.title(), "%d-%b-%Y").date().isoformat()
    eq = {r["SYMBOL"].strip(): r for r in csv.DictReader(open(at("companies.csv"), encoding="utf-8-sig"))}
    isin = {r[" ISIN NUMBER"].strip(): s for s, r in eq.items()}
    names = collections.defaultdict(list)
    for s, r in eq.items():
        names[r["NAME OF COMPANY"].strip().lower()].append(s)

    def symbol(x, code=None, name=None):
        """Companies change symbols; the ISIN or an exact, unique name still finds them."""
        if x in eq:
            return x
        if code in isin:
            return isin[code]
        n = names.get((name or "").strip().lower(), [])
        return n[0] if len(n) == 1 else None

    years, parts = (collections.defaultdict(lambda: collections.defaultdict(list)) for _ in range(2))
    for x in d["annual"]:
        s = symbol(x["symbol"], x.get("isin"), x["companyName"])
        if s and x["xbrl"].endswith(".xml"):
            when = dt.datetime(2000, 1, 1) if x["filingDate"] == "-" else dt.datetime.strptime(x["filingDate"], "%d-%b-%Y %H:%M")
            years[s][iso(x["toDate"]), "C" if x["consolidated"] == "Consolidated" else "S"].append((when, x["xbrl"]))
    ends = {s: collections.Counter(e[5:7] for e, _ in v).most_common(1)[0][0] for s, v in years.items()}
    for x in d["integrated"]:
        s = symbol(x["symbol"], None, x["smName"])
        if s and (x["xbrl"] or "").endswith(".xml"):
            e, m = iso(x["qe_Date"]), re.findall(r"_(\d{6,8})_\d{14}", x["xbrl"])
            when = dt.datetime(2025, 1, 1) + dt.timedelta(seconds=int(m[0]) if m else 0)      # serial numbers rise with time
            (years if e[5:7] == ends.get(s, "03") else parts)[s][e, "C" if x["consolidated"] == "Consolidated" else "S"].append((when, x["xbrl"]))

    def run(ends_):
        """Years in a row, counted back from the latest."""
        out = ends_[-1:]
        for e in reversed(ends_[:-1]):
            if int(out[-1][:4]) - int(e[:4]) == 1:
                out.append(e)
            elif out[-1][:4] != e[:4]:
                break
        return out[::-1]

    jobs, chosen = [], {}
    for s in eq:
        by = {b: run(sorted({e for e, x in years[s] if x == b and "2021-04-01" <= e <= DAY.isoformat()})) for b in "CS"}
        last = max((v[-1] for v in by.values() if v), default=None)
        c, t = by["C"], by["S"]
        # group accounts where they exist, unless they have just begun and the company's own go back further
        b = "C" if c and c[-1] == last and (len(c) >= 3 or len(c) >= len(t) - 1) else "S" if t and t[-1] == last else "C"
        use = by[b][-5:]
        half = max((e for e, x in parts[s] if x == b and (not use or e > use[-1])), default=None)
        chosen[s] = {"basis": b, "years": use, "q": half}
        jobs += [(f"{safe(s)}__{e}{b}", [u for _, u in sorted(years[s][e, b], reverse=True)]) for e in use]
        if half:
            jobs.append((f"{safe(s)}__{half}{b}q", [u for _, u in sorted(parts[s][half, b], reverse=True)]))
    every = {s: {(e, b): [u for _, u in sorted(v, reverse=True)] for d_ in (years[s], parts[s]) for (e, b), v in d_.items()} for s in eq}
    return chosen, jobs, every


def _covers(key: str) -> int:
    p = at("raw", key + ".xml.gz")
    return year(parse(gzip.open(p).read()))[3] if os.path.exists(p) else -1


def settle(chosen, every, urls) -> None:
    """A few yearly filings do not cover a year: the wrong period was sent, or the year-end moved. Look through everything
    else the company filed for that date, then for any other date, and keep the years that are years."""
    def take(sym, end, b, url, half=False):
        key = f"{safe(sym)}__{end}{b}{'q' if half else ''}"
        body = get(url.replace("nseindia.in", "nseindia.com"))
        if not body:
            return 0
        days = year(parse(body))[3]
        return (days, key, body, url)

    def keep(got):
        with gzip.open(at("raw", got[1] + ".xml.gz"), "wb", 5) as f:
            f.write(got[2])
        urls[got[1]] = got[3]

    full = lambda d: 350 <= d <= 380
    for s, c in chosen.items():
        key = lambda e: f"{safe(s)}__{e}{c['basis']}"
        odd = [e for e in c["years"] if 0 < _covers(key(e)) and not full(_covers(key(e)))]
        for e in list(odd):
            for u in every[s].get((e, c["basis"]), []):
                got = take(s, e, c["basis"], u) if u != urls[key(e)] else 0
                if got and full(got[0]):
                    keep(got)
                    odd.remove(e)
                    break
        if not odd:
            continue
        good = {e for e in c["years"] if full(_covers(key(e)))} | {e for (e, b) in every[s] if b == c["basis"] and full(_covers(key(e)))}
        for (e, b), links in sorted(every[s].items(), reverse=True):
            if b == c["basis"] and e not in c["years"] and e >= "2023-01-01":
                for u in links:
                    got = take(s, e, b, u)
                    if got and full(got[0]):
                        keep(got)
                        good.add(e)
                        break
        def run(last):                               # back through the years that end on the same date
            out = [last]
            while (before := next((e for e in good if int(e[:4]) == int(out[0][:4]) - 1 and e[5:7] == last[5:7]), None)):
                out.insert(0, before)
            return out

        if good:
            # Three years in a row that are still recent beat one later year, whose length nothing confirms.
            recent = (DAY - dt.timedelta(days=460)).isoformat()
            run = max((run(e) for e in good), key=lambda r: (r[-1] >= recent, min(len(r), 3), r[-1]))
            later = [e for (e, b) in every[s] if b == c["basis"] and e > run[-1]]
            half = next((e for e in sorted(later, reverse=True) if (int(e[:4]) - int(run[-1][:4])) * 12 + int(e[5:7]) - int(run[-1][5:7]) == 6), None)
            print("moved year-end:", s, c["years"][-1], "->", run)
            c["years"], c["q"] = run[-5:], None
            if half:
                got = take(s, half, c["basis"], every[s][half, c["basis"]][0], True)
                if got:
                    keep(got)
                    c["q"] = half


def main() -> None:
    chosen, jobs, every = plan()
    urls = json.load(open(at("urls.json"))) if os.path.exists(at("urls.json")) else {}
    lock, count = threading.Lock(), collections.Counter()

    def one(job):
        key, options = job
        p = at("raw", key + ".xml.gz")
        if not os.path.exists(p):
            for u in options:                       # a corrected filing can vanish from the archive; the one before it is still there
                body = get(u.replace("nseindia.in", "nseindia.com"))
                if body:
                    with gzip.open(p, "wb", 5) as f:
                        f.write(body)
                    with lock:
                        urls[key] = u
                    break
        with lock:
            urls.setdefault(key, options[0])
            count["there" if os.path.exists(p) else "gone"] += 1
            if sum(count.values()) % 1000 == 0:
                print(dict(count), "of", len(jobs), flush=True)

    with ThreadPoolExecutor(16) as ex:
        list(ex.map(one, jobs))
    settle(chosen, every, urls)
    json.dump(chosen, open(at("plan.json"), "w"))
    json.dump(urls, open(at("urls.json"), "w"))
    print("filings", dict(count))


if __name__ == "__main__":
    main()
