"""Every company on the NSE's main board: stored filings in, one model payload out (same shape as `workspace`).

data/universe holds one record a company, exactly as filed, in 64 compressed files, and `index.json.gz` with one line a
company for search, for the list and for peers. Records are written by tools/universe; nothing here goes online.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import functools
import gzip
import json
import math
import os
import statistics
from typing import Dict, List, Optional

from . import equity as eqm, glance as gl, money
from .auto import N, Auto, _fy as fy, _list, _pc, crore, model, year_of
from .filings import FORMS
from .valuation import wacc
from .workspace import (BANK_INPUTS, Case, CaseError, STEP, _bound, _check, _five, _grp, _inr, _lever, _lines, _r, _row, fcff_workspace)

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "universe")
SOURCE = "https://nsearchives.nseindia.com/corporate/"
SHARDS = 64
US_DATA, US_SHARDS = os.path.join(os.path.dirname(DATA), "us"), 16
US_LABELS = {"CostOfMaterialsConsumed": "Cost of sales", "OtherExpenses": "Research, selling, admin and other operating costs", "OtherIncome": "Other income, net",
             "FinanceCosts": "Interest expense", "EquityShareCapital": "Common stock, at par", "OtherEquity": "Paid-in capital, retained earnings and other",
             "OtherNoncurrentFinancialLiabilities": "Operating lease liabilities, long-term", "BorrowingsNoncurrent": "Long-term debt and finance leases",
             "BorrowingsCurrent": "Short-term debt and debt due within a year", "TradePayablesCurrent": "Accounts payable", "TradeReceivablesCurrent": "Accounts receivable",
             "ProceedsFromIssuingShares": "Raised by issuing shares and options", "ProfitBeforeTax": "Profit before tax"}
FULL = {"asianpaint": "asian_paints", "pidilitind": "pidilite", "hdfcbank": "hdfc_bank"}     # researched by hand; the automatic record steps aside
KIND = {"ordinary": "Company", "bank": "Bank", "nbfc": "Lender or financial company", "life": "Life insurer", "general": "General insurer"}


def _shard(cid: str) -> int:
    return sum(map(ord, cid)) % SHARDS


@functools.lru_cache(maxsize=8)
def _load(i: int, base: str) -> Dict:
    p = os.path.join(base, f"{i:02d}.json.gz")
    recs = json.loads(gzip.open(p).read()) if os.path.exists(p) else {}
    live = _live()
    for cid, rec in recs.items():
        o = live.get(cid)
        if o and rec.get("m") and o["date"] >= rec["m"]["date"]:
            rec["m"] = {**rec["m"], **o}
    for cid, x in _interim(base).items():
        if cid in recs and not recs[cid]["years"]:
            recs[cid]["interim"] = x
    for cid, x in _ptt(base).items():
        if cid in recs:
            recs[cid]["ptt"] = x
    for cid, hand in _by_hand(base).items():
        if cid in recs and not recs[cid]["years"]:
            recs[cid].update(basis=hand["basis"], kind=hand["kind"], hand=hand["note"], years=hand["years"])
    for cid, fix in _amendments(base).items():
        if cid in recs:
            _amend(recs[cid], fix)
    return recs


@functools.lru_cache(maxsize=1)
def _live() -> Dict:
    """Today's prices, written each weekday by tools/live/update.py: price, date, 52-week range and share count after splits."""
    p = os.path.join(os.path.dirname(DATA), "live", "prices.json")
    return json.load(open(p))["co"] if os.path.exists(p) else {}


@functools.lru_cache(maxsize=2)
def _interim(base: str) -> Dict:
    """The latest half-year or quarter filed with the NSE, for companies with no full year there yet (tools/universe/interim.py)."""
    p = os.path.join(base, "interim.json")
    return json.load(open(p)) if os.path.exists(p) else {}


@functools.lru_cache(maxsize=2)
def _ptt(base: str) -> Dict:
    """Companies listed on BSE that trade on the NSE under its "permitted to trade" route, and file nothing with it (tools/universe/ptt.py)."""
    p = os.path.join(base, "ptt.json")
    return json.load(open(p)) if os.path.exists(p) else {}


@functools.lru_cache(maxsize=2)
def _by_hand(base: str) -> Dict:
    """Companies whose results are filed only with BSE, built by hand from their own annual reports, every total checked against the printed one."""
    p = os.path.join(base, "annual.json")
    return json.load(open(p)) if os.path.exists(p) else {}


@functools.lru_cache(maxsize=2)
def _amendments(base: str) -> Dict:
    p = os.path.join(base, "amend.json")
    return json.load(open(p)) if os.path.exists(p) else {}


def _amend(rec: Dict, fix: Dict) -> None:
    """Lines the exchange's form got wrong, left blank, or that the company restated a year later, from the company's own published accounts.

    Each amended year keeps the reason and the link, and the sales it first filed, so growth into that year can still be measured like for like.
    """
    rec["from"], rec["break"], rec["minority"] = fix.get("from"), fix.get("break"), fix.get("minority")
    for y in rec["years"]:
        f = fix.get(y["end"][:4])
        if not f:
            continue
        y["amended"] = {"why": f["why"], "url": f["url"], "tags": [*f.get("P", {}), *f.get("B", {})]}
        if "RevenueFromOperations" in f.get("P", {}):
            y["was"] = y["P"].get("RevenueFromOperations")
        y["P"], y["B"] = {**y["P"], **f.get("P", {})}, {**y["B"], **f.get("B", {})}
        if f.get("minority"):
            y["B"].update(MinorityInterest=f["minority"], ReservesAndSurplus=round(y["B"]["ReservesAndSurplus"] - f["minority"], 2))
            y["amended"]["tags"] = ["MinorityInterest", "ReservesAndSurplus"]


def record(cid: str) -> Optional[Dict]:
    if not cid:
        return None
    if cid.startswith("us-"):
        return _load(sum(map(ord, cid)) % US_SHARDS, US_DATA).get(cid)
    return _load(_shard(cid), DATA).get(cid)


def us_records() -> List[Dict]:
    return [r for i in range(US_SHARDS) for r in _load(i, US_DATA).values()]


@functools.lru_cache(maxsize=2)
def _market(cc: str = "IN") -> Dict:
    if cc == "US":
        p = os.path.join(US_DATA, "market.json")
        mk = json.load(open(p)) if os.path.exists(p) else {"weeks": [], "index": []}
        return {"weeks": mk["weeks"], "nifty": mk["index"], "last": mk["weeks"][-1] if mk["weeks"] else None}
    p = os.path.join(DATA, "market.json")
    return json.load(open(p)) if os.path.exists(p) else {"weeks": [], "nifty": [], "last": None}


@functools.lru_cache(maxsize=1)
def index() -> List[Dict]:
    """Every company, India first by size, then the US. US rows carry cc "US"; their money is in US$ million."""
    rows = []
    for base in (DATA, US_DATA):
        p = os.path.join(base, "index.json.gz")
        rows += json.loads(gzip.open(p).read()) if os.path.exists(p) else []
    return rows


@functools.lru_cache(maxsize=2)
def _ratios(cc: str = "IN") -> List[float]:
    return sorted(r["value"] / r["price"] for r in index() if r.get("value") and r.get("price") and (r.get("cc") or "IN") == cc)


def middle(cc: str = "IN") -> Optional[float]:
    """The value the rules give the middle company, as a share of its price. It says how strict the rules are."""
    return round(statistics.median(_ratios(cc)), 3) if _ratios(cc) else None


def price_date() -> Optional[str]:
    p = os.path.join(os.path.dirname(DATA), "live", "prices.json")
    live = json.load(open(p)).get("dates", {}).get("IN") if os.path.exists(p) else None
    return max(filter(None, [live, _market()["last"]]), default=None)


def _place(value: Optional[float], price: Optional[float], cc: str = "IN") -> Optional[Dict]:
    v = _ratios(cc)
    if not v or not value or not price:
        return None
    return {"below": round(sum(x < value / price for x in v) / len(v), 3), "middle": middle(cc), "n": len(v)}


# ---------------------------------------------------------------- shared parts of every payload
def _day(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def _filings(rec: Dict) -> str:
    n = len(rec["years"])
    return "one yearly filing" if n == 1 else f"{n} yearly filings"


def _foreign_basis(f: Dict) -> str:
    r = f["ratio"]
    what = "one share" if r == 1 else f"one receipt (ADS) traded in New York, which stands for {r:g} of the company's shares"
    rate = "" if f["currency"] == "USD" else f", turned into US$ million at {f['fx']:.6g} dollars to the {f['currency']}, the rate on {_day(f['fx_date'])}, for every year alike"
    return (f"Consolidated figures from its annual reports on form {f['form']} ({f['basis']}), reported in {f['currency']}{rate}. "
            f"Value and price are for {what}")


def _filed(rec: Dict) -> List[Dict]:
    """The three statements as the company typed them into the exchange's form."""
    out, ys = [], [y for y in rec["years"]]
    us = rec.get("cc") == "US"
    src = [{"year": year_of(y["end"]), "text": f"{y['doc']}, for the year to {_day(y['end'])}, audited" if y.get("doc") else f"Annual report on form {(rec.get('foreign') or {}).get('form', '10-K')} for the year to {_day(y['end'])}, audited" if us else f"{'Consolidated' if rec['basis'] == 'C' else 'Standalone'} results for the year to {_day(y['end'])}{', audited' if y['aud'] == 'A' else ''}",
            "url": y["url"] if y["url"].startswith("http") else SOURCE + y["url"]} for y in ys]
    if rec.get("hand"):
        src.insert(0, {"year": year_of(ys[-1]["end"]), "text": rec["hand"], "url": ys[-1]["url"], "fix": True})
    src += [{"year": year_of(y["end"]), "text": f"Correction to {fy(year_of(y['end']))}. {y['amended']['why']}", "url": y["amended"]["url"], "fix": True} for y in ys if y.get("amended")]
    for sec, tags in FORMS[rec["kind"]].items():
        part = "B" if sec == "Balance sheet" else "P"
        rows = [_row(US_LABELS.get(tag, name) if us else name, [y[part].get(tag) for y in ys], "n0", "total" if total else None) for tag, name, total in tags if any(y[part].get(tag) for y in ys)]
        if rows:
            out.append({"title": sec, "cols": [fy(year_of(y["end"])) for y in ys], "fc": None, "rows": rows, "sources": src})
    seg = ys[-1].get("seg") or []
    if len(seg) > 1:
        tot = sum(v for _, v in seg)
        out.append({"title": "Note: sales by business", "cols": [fy(year_of(ys[-1]["end"])), "Share"], "fs": ["n0", "p0"], "fc": None,
                    "rows": [{"label": n, "vals": [_r(v), _r(v / tot)]} for n, v in sorted(seg, key=lambda x: -x[1])]})
    return out


def _prices(rec: Dict) -> Dict:
    us = rec.get("cc") == "US"
    m, mk = rec.get("m"), _market("US" if us else "IN")
    if not m:
        return {}
    pr = [{"date": d, "close": c, "index": x} for d, c, x in zip(mk["weeks"], m["wk"], mk["nifty"]) if c is not None]
    return {"meta": {"fifty_two_week_high": m["hi"], "fifty_two_week_low": m["lo"]}, "prices": pr if len(pr) > 8 else [], "index": "S&P 500" if us else "Nifty 50",
            "source": "Weekly closes from Yahoo Finance, adjusted for splits, against the S&P 500, both starting at 100." if us else "Weekly closes from the NSE's daily files, adjusted for splits and bonuses, both starting at 100."}


def _ties(a: Auto) -> List[Dict]:
    out: Dict[str, List[float]] = {}
    for y, t in zip(a.h.years, a.h.ties):
        for lab, x, z in t:
            out.setdefault(lab, []).append((abs(x - z), y, abs(z)))
    rows = []
    for lab, v in out.items():
        worst = max(v)
        ok = worst[0] <= max(0.5, 0.005 * worst[2])
        rows.append(_check("Against the filing", lab, ok, f"Largest difference in {len(v)} years: ₹{worst[0]:,.2f} crore" + ("" if ok else f", in {fy(worst[1])}. The company typed two figures that disagree"), warn=True))
    return rows


def _half(a: Auto, first_year_sales: Optional[float], what: str) -> List[Dict]:
    h = a.rec.get("half")
    s = h and (h["P"].get("RevenueFromOperations") or h["P"].get("Income"))
    if not s or not first_year_sales or not 170 <= h["days"] <= 190:
        return []
    part = s / first_year_sales
    return [_check("Against what has happened since", f"The first half fits the forecast for {fy(a.h.years[-1] + 1)}", 0.38 <= part <= 0.62,
                   f"{what} of {crore(s)} in the six months to {_day(h['end'])}, {_pc(part, 0)} of the full year we forecast", warn=True)]


def _sales_line(a: Auto) -> str:
    sales = [x[1] for x in a.h.early] + [i.get("revenue", i.get("income")) for i in a.h.items]
    ys = [x[0] for x in a.h.early] + a.h.years
    if len(sales) < 2 or not sales[0] or sales[0] <= 0 or sales[-1] <= 0:
        return ""
    if a.h.breaks:
        g, n = gl.chain(a.h.links, ys)
        return "" if g is None else f"Counted the same way, sales grew {_pc(g)} a year over {n} year{'s' if n > 1 else ''}. {' '.join(a.h.breaks.values())}"
    g = (sales[-1] / sales[0]) ** (1 / (len(sales) - 1)) - 1
    return f"{'Sales' if a.h.kind == 'ordinary' else 'Income'} went from {crore(sales[0])} in {fy(ys[0])} to {crore(sales[-1])} in {fy(ys[-1])}, {_pc(g)} a year."


def _story(a: Auto) -> List[Dict]:
    """What the filings say, in three plain points. Every figure is worked out from them; nothing is judged."""
    t, its = [], a.h.items
    if not its:
        return []
    L, yr = its[-1], fy(a.h.years[-1])
    grow = _sales_line(a)
    if a.h.kind == "ordinary":
        rev = L["revenue"]
        eb = [i["revenue"] - i["cogs"] - i["sga"] for i in its]
        if grow:
            t.append({"title": "Growth", "text": grow})
        if rev > 0:
            pat = L["revenue"] - L["cogs"] - L["sga"] - L["depreciation"] + L["other_income"] - L["interest_expense"] + L["share_of_associates"] - L["exceptional_items"] - L["tax_expense"]
            t.append({"title": "Profit", "text": f"It kept {_pc(eb[-1] / rev)} of sales as EBITDA in {yr}" + (f", against {_pc(eb[0] / its[0]['revenue'])} in {fy(a.h.years[0])}" if len(its) > 1 and its[0]["revenue"] > 0 and not a.h.since else "") + f". Net {'profit' if pat >= 0 else 'loss'} was {crore(abs(pat))}."})
        debt, liquid = L["short_term_debt"] + L["long_term_debt"] + L["lease_liabilities"], L["cash"] + L["investments"]
        cfo, cap = sum(i["cfo"] for i in its), sum(i["capex"] for i in its)
        yrs = f"over {len(its)} years" if len(its) > 1 else f"in {yr}"
        t.append({"title": "Cash and debt", "text": f"Operations {'brought in' if cfo >= 0 else 'used up'} {crore(abs(cfo))} {yrs}, and {crore(cap)} went into plant and other assets. It ended {yr} owing {crore(debt)} in borrowings, leases and other long-term dues, with {crore(liquid)} in cash and investments."})
    else:
        if grow:
            t.append({"title": "Growth", "text": grow})
        its2 = its
        r = its2[-1]["pat"] / ((its2[-1]["equity"] + its2[-2]["equity"]) / 2) if len(its2) > 1 and its2[-1]["equity"] + its2[-2]["equity"] > 0 else None
        t.append({"title": "Profit", "text": f"It made a {'profit' if L['pat'] >= 0 else 'loss'} of {crore(abs(L['pat']))} in {yr}" + (f", {_pc(r)} of average net worth." if r is not None else ".")})
        t.append({"title": "Net worth", "text": f"Net worth was {crore(L['equity'])} at the end of {yr}, {_pc(L['equity'] / L['total_assets'])} of all it holds." if L.get("total_assets") else f"Net worth was {crore(L['equity'])} at the end of {yr}."})
    return t


def _peers(a: Auto, row: Optional[Dict], value: Optional[float]) -> Optional[Dict]:
    """Companies the NSE files under the same industry, nearest in market value. Only for the 750 it classifies."""
    ind = a.rec.get("industry")
    if not ind or not row or not row.get("mcap"):
        return None
    kinds = ("ordinary",) if a.h.kind == "ordinary" else ("bank",) if a.h.kind == "bank" else ("nbfc", "general", "life")
    cc = a.rec.get("cc") or "IN"
    pool = [x for x in index() if (x.get("cc") or "IN") == cc and x["ind"] == ind and x["kind"] in kinds and x["id"] != a.rec["id"] and x.get("mcap") and x.get("pb")]
    pool.sort(key=lambda x: abs(math.log(x["mcap"] / row["mcap"])))
    pick = sorted(pool[:8], key=lambda x: -x["mcap"])
    if len(pick) < 3:
        return None
    fin = a.h.kind != "ordinary"
    keys = [("mcap", "Market value, ₹ crore", "n0"), ("evx", "EV to EBITDA", "x1"), ("pe", "Price to earnings", "x1"), ("pb", "Price to book", "x1"), ("em", "EBITDA margin", "p1"), ("roe", "Return on equity", "p1"), ("beta", "Beta", "n2")]
    if fin:
        keys = [k for k in keys if k[0] not in ("evx", "em")]
    line = lambda x: [_r(x.get(k)) for k, *_ in keys]
    med = {k: (statistics.median(v) if (v := [x[k] for x in pick if x.get(k) is not None]) else None) for k, *_ in keys}
    rows = [{"label": a.rec["name"], "vals": line(row), "s": "total"}] + [{"label": x["name"], "vals": line(x), "id": FULL.get(x["id"], x["id"])} for x in pick]
    rows.append({"label": "Middle of the group", "vals": [None if k in ("mcap", "beta") else _r(med[k]) for k, *_ in keys], "s": "memo"})
    price, imp = a.rec["m"]["price"], []
    for k, lab in (("pe", "On price to earnings"), ("pb", "On price to book")) if fin else (("evx", "On EV to EBITDA"), ("pe", "On price to earnings")):
        v = sorted(x[k] for x in pick if x.get(k))
        if row.get(k) and len(v) >= 3:
            q = [v[len(v) // 4], statistics.median(v), v[-1 - len(v) // 4]]
            f = (lambda z: (z * row["ebitda"] - row["adj"]) / a.rec["m"]["shares"]) if k == "evx" else (lambda z: price * z / row[k])
            if f(q[0]) > 0:
                imp.append({"label": lab, "low": _r(f(q[0]), 2), "mid": _r(f(q[1]), 2), "high": _r(f(q[2]), 2)})
    return {"cols": [x[1] for x in keys], "fs": [x[2] for x in keys], "rows": rows, "implied": imp,
            "note": f"The {len(pick)} companies nearest in market value that {'sit in' if cc == 'US' else 'the NSE files under'} {ind}. The industry is broad, so some are not true rivals. Prices are of {_day(a.rec['m']['date'])}, results of the last full year. Bars run across the middle half of the group.", "sources": []}


def _glance(a: Auto) -> Optional[Dict]:
    """The company in one minute. It needs filings, not a model, so companies without a value have it too."""
    h = a.h
    if not h.items:
        return None
    filed = {year_of(y["end"]): y for y in a.rec["years"]}
    if h.kind == "ordinary":
        rows = gl.ordinary_rows(h.years, h.items, [filed[y]["B"] for y in h.years])
        early = [(y, s, gl.early_profit(filed[y]["P"], p)) for y, s, p in h.early]
        cost = model_cost(a)
    else:
        rows = gl.lender_rows(h.kind, h.years, h.items, [filed[y]["P"] for y in h.years])
        early = [(y, s, p + (filed[y]["P"].get("ProfitLossOfMinorityInterest") or 0.0)) for y, s, p in h.early]
        cost = a.vi.ke if a.vi is not None else None
    return gl.glance(h.kind, rows, early, cost, a.rec["years"][-1].get("seg"), gl.Basis(h.links, h.breaks, h.since, any(y["P"].get(k) for y in a.rec["years"] for k in ("ProfitLossOfMinorityInterest", "ProfitOrLossAttributableToNonControllingInterests"))))


def model_cost(a: Auto) -> Optional[float]:
    """The cost of capital the published model of an industrial company uses."""
    if a.project is None:
        return None
    r, vi, d = a.project.hist.r, a.project.valuation, a.project.drivers
    return wacc(vi, r["total_debt"][-1], vi.wacc_tax_rate if vi.wacc_tax_rate is not None else d["tax_rate"][-1])[0]


def _head(a: Auto, engine: str, method: str) -> Dict:
    rec = a.rec
    return {"id": rec["id"], "engine": engine, "name": rec["name"], "ticker": rec["sym"], "method": method, "auto": True, "reason": a.reason, "caveats": a.caveats}


def _static(a: Auto, headline: str) -> Dict:
    rec = a.rec
    m = rec.get("m")
    return {"reported": _filed(rec) if rec["years"] else [], "reported_basis": (_foreign_basis(rec["foreign"]) if rec.get("foreign") else
                                  f"{'Consolidated' if rec['basis'] == 'C' else 'Standalone'} figures from its own annual reports, as its results are filed with BSE, in ₹ crore" if rec.get("hand") else
                                  "Consolidated figures from its 10-K reports to the SEC (US GAAP), in US$ million. When a later report restates a year, the later figure is used" if rec.get("cc") == "US" else f"{'Consolidated' if rec['basis'] == 'C' else 'Standalone'} results filed with the NSE, in ₹ crore") + (". Older filings have no balance sheet in this form" if rec["years"] and not rec["years"][0]["B"] else ""), "segment_source": None,
            "flags": None, "glance": _glance(a), "market": _prices(rec), "files": {}, "price_date": m["date"] if m else None,
            "content": {"headline": headline, "subtitle": None, "sector": rec.get("industry") or KIND.get(rec.get("kind") or "", "Company"), "short_name": rec["name"], "thesis": _story(a), "risks_upside": [], "risks_downside": [], "monitorables": []}}


# ---------------------------------------------------------------- the three kinds of page
def workspace(cid: str, case: Optional[Case] = None, static: bool = True) -> Dict:
    rec = record(cid)
    if rec is None:
        raise KeyError(cid)
    with money.market(rec.get("cc")):
        a = model(rec)
        out = {"none": _none, "fcff": _fcff, "equity": _equity}[a.engine](a, case or Case(), static)
        out["currency"], out["unit"], out["country"] = money.code(), money.unit(), rec.get("cc") or "IN"
        if out.get("result", {}).get("value") is None:
            out["floor"] = _floor(rec)
        return money.localise(out)


def _none(a: Auto, case: Case, static: bool) -> Dict:
    if not case.empty:
        raise CaseError("There is no model to change for this company yet")
    out = _head(a, "none", "")
    m = a.rec.get("m")
    out.update({"years": a.h.years, "n_hist": len(a.h.years), "result": {"value": None, "fye": None, "price": m["price"] if m else None, "upside": None, "rating": None, "low": None, "high": None, "range_label": "", "weighted": None, "exit": None},
                "statements": [], "drivers": [], "segments": None, "ratios": [], "charts": [], "coc": [], "schedule": [], "terminal": [], "bridge": [], "flows": None, "inputs": [], "fixed": [], "needs": [], "grids": [], "scenarios": None, "sale": None, "outlook": None,
                "multiples": None, "peers": None, "checks": _ties(a), "limits": [], "warnings": [], "levers": [], "chain": []})
    if not a.rec["years"] and a.rec.get("cc") != "US":
        sym = a.rec["sym"]
        out["elsewhere"] = [{"text": "Its accounts on Screener", "url": f"https://www.screener.in/company/{sym}/consolidated/"},
                            {"text": "Search BSE for its results", "url": "https://www.bseindia.com/"}]
    if static:
        out.update(_static(a, "" if a.rec["years"] else a.reason or ""))
    return out


MISREAD = 10
FAR = "The rules come to more than ten times the price. That says they have misread this company, not that the market has, so no value is shown."
COST = "Materials and running costs, share of sales"
RENAME = {"Cost of goods sold, before depreciation": "Materials and running costs", "Selling and other costs, before depreciation": "Staff cost", "Cost of goods, share of revenue": COST,
          "Selling and other costs, share of revenue": "Staff cost, share of sales"}
LIMITS = ["The rules read figures. They do not read the annual report, the news or the competition.", "One growth rate and one margin stand for the whole company, however many businesses it runs.",
          "Investments and associates are taken at book value, which can be far from what they would fetch.", "Leases and other long-term financial liabilities are all counted as debt.",
          "Interest is charged on opening balances, and debt is held where it is."]


def _fcff(a: Auto, case: Case, static: bool) -> Dict:
    rec = a.rec
    out = fcff_workspace("", case, static, project=a.project)
    r = out["result"]
    end = _day(a.h.ends[-1])
    for t in out["statements"]:
        for x in t["rows"]:
            x["label"] = RENAME.get(x["label"], x["label"])
    for g in out["drivers"]:
        for x in g["rows"]:
            x["label"] = RENAME.get(x["label"], x["label"])
    for t in out["ratios"]:
        t["rows"] = [x for x in t["rows"] if x["label"] != "Gross margin"]
    for x in out["fixed"]:
        x["label"] = x["label"].replace("Shares, diluted, crore", "Shares, crore").replace("31 March", " ".join(end.split()[:2]))
        if x["label"].startswith("Less dividends"):
            x["note"] = a.notes["dividends"]
    for x in out["bridge"]:
        if x["label"] == "Minority interest":
            x["label"] = "Minority interest, at book"
        elif x["label"] == "Other debt-like items":
            x["label"] = "Minority interest, beyond book"
    out["bridge"] = [x for x in out["bridge"] if x["v"] or x["total"] or ("Minority" not in x["label"] and "lending" not in x["label"])]
    out["multiples"].update(title="What you pay, and what this value implies", cols=["At the price", "At this value"])
    for x in out["levers"]:
        if x["key"] == "cogs_delta":
            x.update(label="Materials and running costs", help="Share of sales. Lower means a fatter margin")
        elif x["key"] == "wacc_delta":
            x["help"] = x["help"].replace("We use", "The rules give")
    for g in out["grids"]:
        if g["id"] == "ops":
            g["title"], g["corner"] = "Growth and running costs", "Change in cost share, by change in growth"
    own = next((x for x in index() if x["id"] == rec["id"]), None)
    out["peers"] = _peers(a, own, r["value"])
    sales = out["statements"][0]["rows"][0]["vals"]
    if a.h.breaks:                    # growth has to be measured like for like
        g, k = gl.chain(a.h.links, [x[0] for x in a.h.early] + a.h.years)
        for x in out["needs"]:
            if "revenue growth" in x["what"]:
                x["against"] = f"Like for like, {'the last year grew' if k == 1 else f'{k} years averaged'} {_pc(g, 0)}" if g is not None else "No two years count sales the same way"
        if out["outlook"]:
            gl.like_for_like(out["outlook"], a.h.links)
    out["checks"] = _ties(a) + _half(a, sales[a.project.hist.n_hist], "Sales") + [c for c in out["checks"] if c["label"] not in ("Cash agrees with the cash flow statement",)]
    n_fig = sum(len(y["P"]) + len(y["B"]) for y in rec["years"])
    ties = [c for c in out["checks"] if c["group"] == "Against the filing"]
    npass = sum(c["ok"] for c in out["checks"])
    p = out["peers"]
    for c in out["chain"]:
        if c["name"] in ("Reported statements", "Comparable companies"):
            c["sheet"] = ""            # on the page only, not in the workbook
        if c["name"] == "Reported statements":
            c["out"] = f"{_grp(n_fig)} figures from {_filings(rec)}; {sum(x['ok'] for x in ties)} of {len(ties)} totals agree"
        elif c["name"] == "Revenue build and drivers":
            c.update(name="Growth and cost rules", q="Where are sales and margins heading?", sheet="Assumptions")
        elif c["name"] == "Comparable companies":
            c["out"] = (f"{_inr(min(x['mid'] for x in p['implied']))} to {_inr(max(x['mid'] for x in p['implied']))} a share at the group's middle multiples" if p and p["implied"] else "Too few alike to compare" if not p else "No multiple can be compared")
        elif c["name"] == "Model checks":
            c["out"] = f"{npass} of {len(out['checks'])} passed" + (f", {len(out['checks']) - npass} flagged" if npass < len(out["checks"]) else "")
    out.update(_head(a, "fcff", "Three-stage DCF, built by rule"))
    out["limits"] = LIMITS
    r["rating"] = None
    need = next((x for x in out["needs"] if "revenue growth" in x["what"]), None)
    sales_g = _sales_line(a)
    if r["value"] is None or r["value"] <= 0 or r["value"] > MISREAD * r["price"]:
        ev = next(x["v"] for x in out["bridge"] if x["label"] == "Enterprise value")
        out["reason"] = (FAR if r["value"] and r["value"] > 0 else "On average it has not earned enough to cover its costs, so the rules give no value. Set the margin you believe in, and the model values it on that." if statistics.fmean(a.project.hist["ebit"][-3:]) <= 0 else
                         "On these rules, growing takes more cash than the business brings in, so they give no value. Change the growth or the margin, and the model runs again." if ev <= 0 else
                         "What it owes comes to more than the rules find its business worth, so they give no value. Change an assumption, and the model runs again.")
        for k in ("value", "fye", "upside", "low", "high", "weighted", "exit"):
            r[k] = None
        for c in out["chain"]:
            if c["name"] == "Three-stage cash flow (DCF)" and out["reason"] != FAR:
                c["out"] = "Less than what it owes" if ev > 0 else "Less than nothing"
            elif c["name"] == "Scenarios and sensitivity":
                c["out"] = "Move a slider and see where a value appears"
        out["needs"] = [x for x in out["needs"] if "revenue growth" in x["what"]]
        out["sale"] = None
        head = ""
    else:
        ratio = r["value"] / r["price"]
        if ratio > 3 or ratio < 1 / 3:
            out["caveats"] = [f"The value is {'more than three times' if ratio > 3 else 'less than a third of'} the price. When the two are this far apart, the rules have usually missed something the market knows."] + a.caveats
        head = f"To be worth today's price, sales must grow {_pc(need['v'], 0)} a year for ten years." if need and need["v"] > 0 else ""
    out["place"] = _place(r["value"], r["price"], a.rec.get("cc") or "IN")
    if static:
        fl = out.get("flags")
        out.update(_static(a, head))
        out["flags"] = fl
    return out


EQ_LIMITS = ["Net worth, profit and dividends are all the model uses. Loans, deposits, margins and bad loans are shown but not forecast.", "Net worth is taken as filed. If assets are worth less than the books say, so is the company.",
             "Subsidiaries count through the group's own accounts, not at market price.", "The rules read figures. They do not read the annual report, the news or the regulator's findings."]
EQ_INPUTS = [("risk_free_rate", "Riskless rate", "p2", 0.0, 0.15), ("beta", "Beta", "n2", 0.1, 3.0), ("equity_risk_premium", "Equity risk premium", "p2", 0.0, 0.2), ("terminal_growth", "Growth for ever", "p2", 0.0, 0.10),
             ("long_run_roe", "Return on equity, long run", "p1", 0.0, 0.60), ("price", "Share price", "r2", 0.01, 1e6)]
EQ_LINES = {"bank": [("Income", [("income", "Total income"), ("finance_cost", "Interest paid"), ("opex", "Operating expenses"), ("provisions", "Provisions"), ("pbt", "Profit before tax")]), ("What it holds and owes", [("loans", "Loans"), ("investments", "Investments"), ("deposits", "Deposits"), ("borrowings", "Borrowings"), ("total_assets", "Total assets")])],
            "nbfc": [("Income", [("income", "Total income"), ("finance_cost", "Interest paid"), ("opex", "Operating expenses"), ("provisions", "Provision for bad loans"), ("pbt", "Profit before tax")]), ("What it holds and owes", [("loans", "Loans"), ("investments", "Investments"), ("deposits", "Deposits"), ("borrowings", "Borrowings"), ("total_assets", "Total assets")])],
            "general": [("Income", [("premium", "Gross premium written"), ("earned", "Premium earned"), ("claims", "Claims"), ("opex", "Running costs and commission"), ("pbt", "Profit before tax")]), ("What it holds", [("investments", "Investments"), ("total_assets", "Sources of funds")])]}


def _equity(a: Auto, case: Case, static: bool) -> Dict:
    rec, h, vi0, d0 = a.rec, a.h, a.vi, a.drivers
    d = {k: list(v) for k, v in d0.items()}
    for k, v in case.drivers.items():
        if k not in d:
            raise CaseError(f"Unknown assumption {k}")
        d[k] = _five({"roe": "Return on equity", "payout": "Dividend payout"}[k], v, N, *((-0.5, 1.0) if k == "roe" else (0.0, 1.0)))
    lv = {}
    for k, v in case.levers.items():
        if k not in ("ke_delta", "roe_delta"):
            raise CaseError(f"Unknown lever {k}")
        lv[k] = _bound(k, v, -0.15, 0.15)
    spec = {k: (lab, lo, hi, f) for k, lab, f, lo, hi in EQ_INPUTS}
    ch = {}
    for k, v in case.inputs.items():
        if k not in spec:
            raise CaseError(f"Unknown input {k}")
        ch[k] = _bound(spec[k][0], v, *spec[k][1:])
    vi = dataclasses.replace(vi0, **ch)
    rd, kd = lv.get("roe_delta", 0.0), lv.get("ke_delta", 0.0)
    d["roe"] = [x + rd for x in d["roe"]]
    vr = dataclasses.replace(vi, long_run_roe=vi.long_run_roe + rd)
    last = h.years[-1]
    try:
        res = eqm.run(a.bv0, last, d, vr, kd)
        g = eqm.grid(a.bv0, last, d, vr, kd)
        i_roe, i_ke = eqm.implied_roe(a.bv0, last, d, vr, kd), eqm.implied_ke(a.bv0, last, d, vr)
    except eqm.EquityError as e:
        raise CaseError(str(e))
    H, years = len(h.years), h.years + res.years
    cols, fc = [fy(y) for y in years], [fy(y) for y in res.years]
    its = h.items
    bv = [i["equity"] for i in its]
    pat = [i["pat"] for i in its]
    roe_h = [pat[0] / bv[0]] if H == 1 and bv[0] > 0 else [None] + [pat[k] / ((bv[k] + bv[k - 1]) / 2) if bv[k] + bv[k - 1] > 0 else None for k in range(1, H)]
    f = res.rows
    close = f["close"]
    avg_roe = [f["pat"][t] / ((f["open"][t] + close[t]) / 2) if f["open"][t] + close[t] > 0 else None for t in range(N)]
    pad = [None] * N
    statements = [{"title": "Net worth, year by year", "cols": cols, "fc": H, "rows": [
        _row("Net worth, start of year", [None] + bv[:-1] + f["open"]), _row("Profit to the owners", pat + f["pat"]), _row("Dividends", [None] * H + f["dividends"]), _row("Net worth, end of year", bv + close, "n0", "total"),
        _row("Difference: opening plus profit less dividends less closing", [None] * H + [f["open"][t] + f["pat"][t] - f["dividends"][t] - close[t] for t in range(N)], "n2", "check")]}]
    for title, items in EQ_LINES[h.kind]:
        rows = [_row(lab, [i.get(k) for i in its], "n0", "total" if k in ("pbt", "total_assets") else None) for k, lab in items if any(i.get(k) for i in its)]
        statements.append({"title": title + ", as filed", "cols": cols[:H], "fc": None, "rows": rows})
    drivers = [{"title": "Return and dividends", "rows": [
        {"key": "roe", "label": "Return on opening net worth", "f": "p1", "step": 0.005, "hist": [None] + [_r(pat[k] / bv[k - 1]) if bv[k - 1] > 0 else None for k in range(1, H)], "vals": [_r(x) for x in d["roe"]], "model": [_r(x) for x in d0["roe"]], "note": a.notes["roe"]},
        {"key": "payout", "label": "Dividend payout", "f": "p1", "step": 0.01, "hist": [None] * H, "vals": [_r(x) for x in d["payout"]], "model": [_r(x) for x in d0["payout"]], "note": a.notes["payout"]}]}]
    div = lambda x, y: x / y if x is not None and y else None
    c = lambda k: [i.get(k) for i in its]
    ratios = [{"title": "Returns and growth", "cols": cols, "fc": H, "rows": [_row("Return on average equity", roe_h + avg_roe, "p1"),
               _row("Growth in net worth", [None] + [bv[k] / bv[k - 1] - 1 if bv[k - 1] > 0 else None for k in range(1, H)] + f["growth"], "p1")]}]
    q = {"bank": [("Cost to income", [div(x, y - z) if y is not None and z is not None else None for x, y, z in zip(c("opex"), c("income"), c("finance_cost"))], "p1"), ("Provisions, share of loans", [div(x, y) for x, y in zip(c("provisions"), c("loans"))], "p2"),
                  ("Loans to deposits", [div(x, y) for x, y in zip(c("loans"), c("deposits"))], "p1"), ("Return on year-end assets", [div(x, y) for x, y in zip(pat, c("total_assets"))], "p2"), ("Equity, share of assets", [div(x, y) for x, y in zip(bv, c("total_assets"))], "p1")],
         "nbfc": [("Interest paid, share of income", [div(x, y) for x, y in zip(c("finance_cost"), c("income"))], "p1"), ("Provisions, share of loans", [div(x, y) if y else None for x, y in zip(c("provisions"), c("loans"))], "p2"),
                  ("Return on year-end assets", [div(x, y) for x, y in zip(pat, c("total_assets"))], "p2"), ("Equity, share of assets", [div(x, y) for x, y in zip(bv, c("total_assets"))], "p1")],
         "general": [("Claims, share of premium earned", [div(x, y) for x, y in zip(c("claims"), c("earned"))], "p1"), ("Running costs, share of premium written", [div(x, y) for x, y in zip(c("opex"), c("premium"))], "p1")]}[h.kind]
    ratios.append({"title": "The business, as filed", "cols": cols[:H], "fc": None, "rows": [_row(lab, v, fm) for lab, v, fm in q if any(x for x in v)]})
    ke, gg, lr = res.ke, vr.terminal_growth, vr.long_run_roe
    coc = [("Riskless rate", vi.risk_free_rate, "p2", None), ("Beta × equity risk premium", vi.beta * vi.equity_risk_premium, "p2", None)] + ([("Your adjustment", kd, "p2", None)] if kd else []) + [("Cost of equity", ke, "p2", "total")]
    fy2 = [fy(res.years[-1] + 1 + i) for i in range(eqm.FADE)]
    sch = lambda t, cs, R: {"title": t, "cols": cs, "fc": 0, "rows": [_row("Net worth, start of year", R["open"]), _row("Return on it", R["roe"], "p1"), _row("Profit", R["pat"]), _row(f"Less what shareholders ask, {_pc(ke, 2)} of it", [-ke * x for x in R["open"]]),
                                                                     _row("Profit beyond that", R["ri"], "n0", "total"), _row("Worth today", R["pv"], "n0", "total")]}
    end = " ".join(_day(h.ends[-1]).split()[:2])
    endbv = res.fade["open"][-1] * (1 + res.fade["growth"][-1])
    terminal = [("Net worth at that point", endbv, "n0", None), ("Fair price to book from then on", res.justified_pb, "x2", None), ("Worth today, beyond net worth", res.pv_terminal, "n0", "total")]
    bridge = [("Net worth today", res.bv0), (f"Profit beyond the asking rate, {fc[0]} to {fc[-1]}", res.pv_ri), ("Fade years", res.pv_fade), ("Everything after", res.pv_terminal), ("Equity value", res.equity_value, True)]
    note = {**a.notes}
    inputs = [{"key": k, "label": lab, "f": fm, "step": 0.0025 if fm == "p2" else STEP[fm], "val": _r(getattr(vi, k)), "model": _r(getattr(vi0, k)), "note": note.get(k, "")} for k, lab, fm, *_ in EQ_INPUTS]
    fixed = [("Shares, crore", vi.shares, "n2", note["shares"]), (f"Equity value a share, {end}", res.value_fye, "r2", ""), (f"Rolled forward {vi.roll_forward_years:.2f} years at the cost of equity", res.value_fye * (1 + ke) ** vi.roll_forward_years, "r2", note["roll_forward"]),
             ("Less dividends paid since", -vi.dividends_since_valuation_date, "r2", note["dividends"])]
    now = roe_h[-1]
    needs = [{"v": _r(v), "f": "p1", "what": w, "against": t} for v, w, t in ((i_roe, "return on net worth, every year from now", f"It earned {_pc(now)} in {fy(last)}" if now is not None else ""), (i_ke, "cost of equity", f"The model uses {_pc(ke)}")) if v is not None]
    fd = res.fade
    pays = f["dividends"] + [fd["pat"][k] - fd["open"][k] * fd["growth"][k] for k in range(5)]
    sold = gl.sale_equity(last + len(pays), pays, fd["pat"][4], ke, res.value, vi.shares, vi.roll_forward_years, vi.dividends_since_valuation_date, 0.0, vi.price, pat[-1])
    if (extra := gl.need_line(sold)):
        needs.append(extra)
    grid = {"id": "ke_roe", "title": "Return and the cost of equity", "corner": "Long-run return, by cost of equity", "cf": "p1", "rf": "p1", "cols": [_r(x) for x in g["cols"]], "rows": [_r(x) for x in g["rows"]], "grid": [[_r(x, 2) for x in row] for row in g["grid"]],
            "note": "Each row moves the return in every year, not only at the end."}
    val, price = res.value, vi.price
    low, high = grid["grid"][1][3], grid["grid"][3][1]
    own = next((x for x in index() if x["id"] == rec["id"]), None)
    peers = _peers(a, own, val)
    eq0, p0, p1 = bv[-1], pat[-1], f["pat"][0]
    dv = lambda v, x: v * vi.shares / x if x > 0 else None
    mult = {"title": "What you pay, and what this value implies", "cols": ["At the price", "At this value"], "fc": None, "rows": [_row(f"Price to book, {fy(last)}", [dv(price, eq0), dv(val, eq0)], "x2"), _row(f"Price to earnings, {fy(last)}", [dv(price, p0), dv(val, p0)], "x1"), _row(f"Price to earnings, {fc[0]}", [dv(price, p1), dv(val, p1)], "x1")]}
    checks = _ties(a) + _half(a, None, "") + [
        _check("Inside the model", "Net worth moves with profit and dividends", True, "By construction, in every forecast year"),
        _check("Inside the model", "Cost of equity is above growth for ever", ke > gg, f"{_pc(ke)} against {_pc(gg)}"),
        _check("Inside the model", "Growth for ever stays below the riskless rate", gg <= vi.risk_free_rate, f"{_pc(gg)} against {_pc(vi.risk_free_rate, 2)}", warn=True),
        _check("Inside the model", "Growth for ever can be paid for out of profit", lr > gg, f"A return of {_pc(lr)} against growth of {_pc(gg)}", warn=True),
        _check("Inside the model", "Most of the value is net worth it already has", res.bv0 >= 0.5 * res.equity_value, f"{_pc(res.bv0 / res.equity_value, 0) if res.equity_value > 0 else 'None'} of the value", warn=True)]
    npass = sum(x["ok"] for x in checks)
    n_fig = sum(len(y["P"]) + len(y["B"]) for y in rec["years"])
    ties = [x for x in checks if x["group"] == "Against the filing"]
    chain = [("filings", "Reported statements", "What did the company report?", f"{_grp(n_fig)} figures from {_filings(rec)}; {sum(x['ok'] for x in ties)} of {len(ties)} totals agree"),
             ("analysis", "Ratio analysis", "How good is the business?", f"{_pc(now)} earned on net worth in {fy(last)}" if now is not None else "Too few years to measure"),
             ("forecast", "Return and dividend rules", "What will it earn on its net worth?", f"{_pc(d['roe'][0])} in {fc[0]}, {_pc(d['roe'][-1])} by {fc[-1]}"),
             ("statements", "Net worth forecast", "What will it earn and keep?", f"Profit of {crore(f['pat'][-1])} in {fc[-1]}, on net worth of {crore(f['open'][-1])}"),
             ("valuation", "Cost of equity", "What return should investors ask for?", f"{_pc(ke, 2)} a year"),
             ("valuation", "Residual income", "What is that worth today?", f"{_inr(val)} a share" if val > 0 else "Less than nothing"),
             ("cases", "Sensitivity", "What if we are wrong?", f"{_inr(low)} to {_inr(high)} if the return moves 1.5 points and the asking rate half a point" if low and high and low > 0 else "See the table"),
             ("cases", "Reverse valuation", "What would make today's price fair?", f"A {_pc(i_roe)} return on net worth, every year" if i_roe is not None else "Nothing in a sensible range"),
             ("peers", "Comparable companies", "What do others trade at?", f"{_inr(min(x['mid'] for x in peers['implied']))} to {_inr(max(x['mid'] for x in peers['implied']))} a share at the group's middle multiples" if peers and peers["implied"] else "Too few alike to compare"),
             ("checks", "Model checks", "Can the model be trusted?", f"{npass} of {len(checks)} passed" + (f", {len(checks) - npass} flagged" if npass < len(checks) else ""))]
    out = {"years": years, "n_hist": H, "result": {"value": _r(val, 2), "fye": _r(res.value_fye, 2), "price": price, "upside": _r(val / price - 1), "rating": None, "low": low, "high": high, "range_label": "Return 1.5 points either way", "weighted": None, "exit": None},
           "statements": statements, "drivers": drivers, "segments": None, "ratios": ratios,
           "charts": [{"title": "Profit", "kind": "bars", "vals": [_r(x) for x in pat + f["pat"]], "f": "n0"}, {"title": "Return on average equity", "kind": "line", "vals": [_r(x) for x in roe_h + avg_roe], "f": "p1"}, {"title": "Net worth", "kind": "bars", "vals": [_r(x) for x in bv + close], "f": "n0"}],
           "sale": sold, "outlook": gl.outlook(years, H, [("Net profit", pat + f["pat"]), ("Net worth", bv + close)]),
           "coc": _lines(coc), "schedule": [sch("Five forecast years", fc, f), sch("Fade years", fy2, res.fade)], "terminal": _lines(terminal), "bridge": [{"label": x[0], "v": _r(x[1], 1), "total": len(x) > 2} for x in bridge], "flows": None,
           "inputs": inputs, "fixed": _lines(fixed, note=True), "needs": needs, "grids": [grid], "scenarios": None, "multiples": mult, "peers": peers, "checks": checks,
           "chain": [dict(zip(("tab", "name", "q", "out"), x)) | {"sheet": ""} for x in chain], "limits": EQ_LIMITS, "warnings": res.warnings,
           "levers": [_lever("roe_delta", "lever", "Return on equity, every year", rd, 0, -0.10, 0.10, 0.005, "pp", "Moves the whole path, near and far"),
                      _lever("ke_delta", "lever", "Cost of equity", kd, 0, -0.05, 0.05, 0.0025, "wacc", f"The rules give {_pc(ke - kd, 2)}" + (f"; the price needs {_pc(i_ke)}" if i_ke is not None else "")),
                      _lever("long_run_roe", "input", "Return on equity, long run", vi.long_run_roe, vi0.long_run_roe, 0.04, 0.40, 0.005, "p1", "Where the return settles after fifteen years"),
                      _lever("terminal_growth", "input", "Growth for ever", vi.terminal_growth, vi0.terminal_growth, 0.02, 0.07, 0.0025, "p2", f"The riskless rate is {_pc(vi.risk_free_rate, 2)}")]}
    out.update(_head(a, "equity", "Residual income on net worth, built by rule"))
    head = f"To be worth today's price, it must earn {_pc(i_roe)} on its net worth every year from now on." if i_roe is not None else ""
    if val <= 0 or val > MISREAD * price:
        out["reason"] = FAR if val > 0 else "The rules find less than nothing left for shareholders, so they give no value. Set the return you believe in, and the model values it on that."
        for k in ("value", "fye", "upside", "low", "high"):
            out["result"][k] = None
        out["sale"], out["needs"] = None, [x for x in out["needs"] if "whole business" not in x["what"]]
    elif val / price > 3 or val / price < 1 / 3:
        out["caveats"] = [f"The value is {'more than three times' if val > price else 'less than a third of'} the price. When the two are this far apart, the rules have usually missed something the market knows."] + a.caveats
    out["place"] = _place(out["result"]["value"], price, a.rec.get("cc") or "IN")
    if static:
        out.update(_static(a, head))
    return out




def workbook(cid: str, path: str) -> str:
    """The Excel model of an automatic company, formulas live. Made when it is asked for; nothing is stored."""
    rec = record(cid)
    with money.market((rec or {}).get("cc")):
        return _workbook(cid, path)


def _dollars(path: str) -> str:
    """A workbook written in rupee words, reworded for a US company. Formulas and figures are left as they are."""
    import openpyxl
    wb = openpyxl.load_workbook(path)
    swap = [("INR crore", "US$ million"), ("INR", "USD"), ("(cr)", "(mn)"), (" crore", " million"), ("₹", "$"), ("the NSE", "the SEC"), ("paise", "cents")]
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and not c.value.startswith("="):
                    v = c.value
                    for a, b in swap:
                        v = v.replace(a, b)
                    c.value = money.words(v)
                if "₹" in (c.number_format or ""):
                    c.number_format = c.number_format.replace("₹", "$")
    wb.save(path)
    return path


def _workbook(cid: str, path: str) -> str:
    out = _workbook_inr(cid, path)
    return _dollars(out) if money.us() else out


def _workbook_inr(cid: str, path: str) -> str:
    from .analytics import implied_growth_cagr, implied_terminal_growth, implied_wacc, operating_grid
    from .excel import export_workbook
    from .forecast import forecast
    from .valuation import DEFAULT_SCENARIOS, run_scenarios
    a = model(record(cid) or {"years": [], "listed": "2000-01-01"})
    if a.engine == "equity":
        from .equity_excel import export_equity_workbook
        keys = ("income", "finance_cost", "opex", "provisions", "pat", "equity", "loans", "deposits", "borrowings", "premium", "earned", "claims", "total_assets")
        hist = {k: [i.get(k) for i in a.h.items] for k in keys}
        return export_equity_workbook(path, a.rec["name"], a.rec["sym"], a.h.kind, a.h.years, hist, a.drivers, a.vi, a.notes, workspace_of(a)["result"]["value"])
    if a.engine != "fcff":
        raise KeyError(cid)
    p = a.project
    fin = forecast(p.hist, p.drivers)
    outs, weighted = run_scenarios(p.hist, p.drivers, p.valuation, DEFAULT_SCENARIOS)
    extra = {"operating_grid": operating_grid(p.hist, p.drivers, p.valuation), "implied_wacc": implied_wacc(fin, p.valuation), "implied_cagr": implied_growth_cagr(p.hist, p.drivers, p.valuation),
             "implied_g": implied_terminal_growth(fin, p.valuation), "cagr_years": 10, "price_at_export": p.valuation.price}
    src = a.rec["years"]
    lines = ["This model was built by rule from the company's own filings. Nobody has reviewed it, so it carries no rating. For education only, not investment advice."] + [
        f"{fy(year_of(y['end']))}: {y['url'] if y['url'].startswith('http') else SOURCE + y['url']}" for y in src] + [f"Note: {c}" for c in a.caveats]
    return export_workbook(path, p.company, p.ticker, p.unit, fin, p.valuation, DEFAULT_SCENARIOS, outs, weighted, notes=p.notes, engine_checks=extra, by_rule=lines)


# ---------------------------------------------------------------- one line a company, for search, the list and peers
def summary(rec: Dict) -> Dict:
    with money.market(rec.get("cc")):
        return _summary(rec)


def _summary(rec: Dict) -> Dict:
    a = model(rec)
    m = rec.get("m") or {}
    row = {"id": rec["id"], "cc": rec.get("cc") or "IN", "sym": rec["sym"], "name": rec["name"], "ind": rec.get("industry"), "kind": rec.get("kind"), "engine": a.engine, "price": m.get("price"), "date": m.get("date"), "value": None, "reason": a.reason, "fy": a.h.years[-1] if a.h.years else None}
    if m.get("price") and m.get("shares"):
        row["mcap"] = round(m["price"] * m["shares"], 1)
    if a.engine != "none":
        w = workspace_of(a)
        r = w["result"]
        row.update(value=r["value"], reason=w["reason"], beta=a.vi.beta)
        growth = next((x["v"] for x in w["needs"] if "revenue growth" in x["what"]), None) if a.engine == "fcff" else None
        row["need"] = None if growth is None else round(growth, 3)
        L = a.h.items[-1]
        if a.engine == "fcff":
            r0 = a.project.hist.r
            own = r0["equity"][-1] - r0["minority_interest"][-1]
            pat = r0["net_income_owners"][-1]
            adj = r0["total_debt"][-1] - r0["cash"][-1] - r0["investments"][-1] - r0["investments_in_associates"][-1] + r0["minority_interest"][-1]
            eb = r0["ebitda"][-1]
            row.update(em=_r(eb / r0["revenue"][-1], 4), ebitda=_r(eb, 2), adj=_r(adj, 2))
            ev = row["mcap"] + adj
            if eb > 0 and 0 < ev / eb < 200:
                row["evx"] = _r(ev / eb, 2)
            k = -2 if len(r0["equity"]) > 1 else -1
            prev = r0["equity"][k] - r0["minority_interest"][k]
        else:
            own, pat, prev = L["equity"], L["pat"], a.h.items[-2 if len(a.h.items) > 1 else -1]["equity"]
        if pat > 0 and row["mcap"] / pat < 300:
            row["pe"] = _r(row["mcap"] / pat, 2)
        if own > 0:
            row["pb"] = _r(row["mcap"] / own, 2)
            if own + prev > 0:
                row["roe"] = _r(pat / ((own + prev) / 2), 4)
    if row["value"] is None:
        row["floor"] = (_floor(rec) or {}).get("value")
    return row


def _floor(rec: Dict) -> Optional[Dict]:
    """What the shareholders own on the books, a share: the latest net worth over the shares in issue.

    Shown only where the earnings model gives no value. It is not a value of the business: it says what the balance sheet
    holds for each share if its assets and debts are taken at the amounts in the accounts.
    """
    m, ys = rec.get("m") or {}, rec.get("years") or []
    last = ys[-1] if ys else rec.get("interim")
    if not last or not m.get("shares"):
        return None
    B = last["B"]
    own = B.get("EquityAttributableToOwnersOfParent")
    if own is None:
        own = (B.get("Equity") or 0) - (B.get("NonControllingInterest") or 0)
    if not own or own <= 0:
        return None
    v = own / m["shares"]
    fy = f"FY{year_of(last['end']) % 100:02d}" if ys else f"{_day(last['end'])}, from its latest results filed with the NSE"
    return {"value": round(v, 2), "equity": round(own, 1), "fy": fy,
            "note": f"Net worth a share at the end of {fy}: what the balance sheet holds for each share, with assets and debts at the amounts in the accounts. "
                    "It is not a value of the business, which the earnings rules could not give."}


def workspace_of(a: Auto) -> Dict:
    return {"fcff": _fcff, "equity": _equity}[a.engine](a, Case(), False)
