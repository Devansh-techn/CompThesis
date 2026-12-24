"""Step 4. Daily files -> one market record a company: closes adjusted for splits and bonuses, two-year weekly beta, 52-week range, dividends.

The exchange's "previous close" is not adjusted, so its list of corporate actions is used: the ratio is read from the
wording of each one, and a week with an action that moves the price for another reason (a demerger, a rights issue, or
wording that cannot be read) is left out of beta."""
import collections
import csv
import datetime as dt
import glob
import gzip
import io
import json
import math
import os
import re
import zipfile

from .common import at

AMOUNT = r"(?:rs?\.?|re\.?|inr)\s*\.?\s*(\d+(?:\.\d+)?)"
OTHER = ("demerger", "scheme of arr", "rights", "spin", "amalgam", "capital reduc")


def ratio(text: str):
    """What the action does to the price of one share: a 1:1 bonus or a 2-for-1 split gives 0.5. None when it cannot be read."""
    f, x = 1.0, text.lower()
    m = re.search(r"bonus[^0-9]*(\d+)\s*:\s*(\d+)", x)
    if m:
        f *= int(m[2]) / (int(m[1]) + int(m[2]))
    if "split" in x or "sub-division" in x or "consolidation" in x:
        n = [float(v) for v in re.findall(AMOUNT, x)]
        if len(n) < 2 or not n[-2]:
            return None
        f *= n[-1] / n[-2]
    return f


def dividend(text: str) -> float:
    x = text.lower()
    if "dividend" not in x:
        return 0.0
    if x.startswith("distribut"):                    # trusts give the total first, then its parts
        return float((re.findall(r"(\d+(?:\.\d+)?)", x) or [0])[0])
    return sum(float(v) for v in re.findall(AMOUNT + r"\s*(?:/-)?\s*(?:per|-|/|p)", x)) or sum(float(v) for v in re.findall(AMOUNT, x)[:1])


def load():
    acts = collections.defaultdict(set)
    for a in json.load(open(at("actions.json"))):
        try:
            acts[a["symbol"]].add((dt.datetime.strptime(a["exDate"].title(), "%d-%b-%Y").date(), a["subject"]))
        except ValueError:
            continue
    days = {dt.date.fromisoformat(os.path.basename(p)[:10]): json.load(gzip.open(p)) for p in sorted(glob.glob(at("px", "*.json.gz")))}
    days = {d: x for d, x in days.items() if x["nifty"] and x["px"]}
    z, caps = zipfile.ZipFile(at("shares.zip")), {}
    for r in csv.DictReader(io.TextIOWrapper(z.open(next(n for n in z.namelist() if n.lower().startswith("mcap"))), "utf-8")):
        r = {k.strip(): (v or "").strip() for k, v in r.items()}
        if r["Series"] in ("EQ", "BE", "BZ") or r["Symbol"] not in caps:
            caps[r["Symbol"]] = r
    return acts, days, caps


def company(px, acts, cap, nifty, weeks, first, last):
    """px: {day: [close, previous close, high, low, turnover]}"""
    moves, bad, unread = [], set(), []
    for d, t in acts:
        if not first <= d <= last:
            continue
        r = ratio(t)
        if r is None or any(w in t.lower() for w in OTHER):
            bad.add(d.isocalendar()[:2])
        if r is None:
            unread.append(t)
        elif r != 1.0:
            moves.append((d, r, t))
    adj = lambda d: math.prod(r for e, r, _ in moves if e > d)
    close = {d: v[0] * adj(d) for d, v in px.items()}
    held = [d for d in weeks if d in close]
    pairs = [(close[b] / close[a] - 1, nifty[b] / nifty[a] - 1) for a, b in zip(held, held[1:]) if (b - a).days <= 11 and b.isocalendar()[:2] not in bad]
    beta = None
    if len(pairs) >= 52:
        ms, mi = (sum(p[k] for p in pairs) / len(pairs) for k in (0, 1))
        beta = sum((s - ms) * (i - mi) for s, i in pairs) / sum((i - mi) ** 2 for _, i in pairs)
    end, year = max(close), [d for d in close if d > last - dt.timedelta(365)]
    return {"date": str(end), "price": round(px[end][0], 2), "hi": round(max(px[d][2] * adj(d) for d in year), 2) if year else None, "lo": round(min(px[d][3] * adj(d) for d in year), 2) if year else None,
            "beta": None if beta is None else round(beta, 3), "weeks": len(pairs), "divs": [[str(d), round(v * adj(d), 4)] for d, t in acts if first <= d <= last and (v := dividend(t))],
            "splits": [[str(d), r, t] for d, r, t in moves], "shares": float(cap["Issue Size"]) / 1e7 if cap.get("Issue Size") else None, "face": float(cap["Face Value(Rs.)"]) if cap.get("Face Value(Rs.)") else None,
            "wk": [round(close[d], 2) if d in close else None for d in weeks[-53:]]}, unread


def main() -> None:
    acts, days, caps = load()
    first, last, nifty = min(days), max(days), {d: x["nifty"] for d, x in days.items()}
    weeks = sorted({d.isocalendar()[:2]: d for d in sorted(days)}.values())              # the last trading day of each week
    out, unread = {}, []
    for r in csv.DictReader(open(at("companies.csv"), encoding="utf-8-sig")):
        s = r["SYMBOL"].strip()
        px = {d: x["px"][s] for d, x in days.items() if s in x["px"]}
        if px:
            out[s], u = company(px, sorted(acts.get(s, [])), caps.get(s, {}), nifty, weeks, first, last)
            unread += [(s, t) for t in u]
    json.dump({"weeks": [str(d) for d in weeks[-53:]], "nifty": [nifty[d] for d in weeks[-53:]], "last": str(last), "co": out}, open(at("market.json"), "w"))
    print("priced", len(out), "to", last, "without beta", sum(v["beta"] is None for v in out.values()), "actions that could not be read", unread)


if __name__ == "__main__":
    main()
