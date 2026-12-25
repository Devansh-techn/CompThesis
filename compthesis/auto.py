"""A model for any listed company, built by rule from what it filed.

The same rules run for every company, so two companies can be compared, and each rule writes down the numbers it used.
Nobody has read these companies' annual reports: the result is a starting point, it carries no rating, and the page says so.

Industrial companies go through the engine that values Asian Paints (`forecast`, `valuation`). Banks, other lenders and
insurers go through `equity`. A company the rules cannot value still opens, with its filings and the reason.
"""
from __future__ import annotations

import datetime as dt
import math
import statistics
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from . import equity as eqm
from .forecast import forecast
from .filings import Unusable, lender, ordinary
from .ratios import hist_driver_series
from .schema import Drivers, Project, ValuationInputs, build_historical
from .valuation import run_dcf, wacc

RF, ERP = 0.0542, 0.0708
TAX = 0.2517                       # section 115BAA with surcharge and cess: what most companies now pay
G_LONG, G_FOREVER, SPREAD = 0.08, 0.05, 0.045
N = 5
RF_NOTE = "Ten-year government bond, 7.29% on 22 December 2026, less 1.87% for the risk that India defaults (Damodaran, January 2026)."
ERP_NOTE = "What shares in India should earn above that rate: Damodaran's total for India, updated 5 January 2026."


@dataclass(frozen=True)
class Rules:
    """What changes with the market a company is listed in. Everything else in the rules is the same for every company."""
    rf: float
    erp: float
    tax: float
    g_long: float
    g_forever: float
    rf_note: str
    erp_note: str
    tax_note: str
    index: str
    kd: Tuple[float, float]
    ir: Tuple[float, float]


INDIA = Rules(RF, ERP, TAX, G_LONG, G_FOREVER, RF_NOTE, ERP_NOTE, "25.2%, the rate most Indian companies now pay", "Nifty 50", (0.07, 0.12), (0.05, 0.14))
US = Rules(0.0498, 0.0462, 0.25, 0.05, 0.04,
           "Ten-year US Treasury, 4.98% on 18 December 2026 (the Treasury's daily par yield). The US government is taken not to default.",
           "What US shares should earn above that rate: Damodaran's implied premium for the S&P 500, 4.62% on 1 December 2026.",
           "25%, the 21% federal rate plus a typical state tax", "S&P 500", (0.045, 0.10), (0.03, 0.12))


def rules(rec: Dict) -> Rules:
    return US if rec.get("cc") == "US" else INDIA


def _pc(x: float, d: int = 1) -> str:
    return f"{x * 100:.{d}f}%".replace("-", "−")


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _path(a: float, b: float, n: int = N) -> List[float]:
    """n steps that end at b, starting one step away from a."""
    return [a + (b - a) * (t + 1) / n for t in range(n)]


def _line(a: float, b: float, n: int = N) -> List[float]:
    """n steps that start at a and end at b."""
    return [a + (b - a) * t / (n - 1) for t in range(n)]


def _list(xs: List[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def year_of(end: str) -> int:
    """The year a filing's year belongs to. A 52- or 53-week year can end in the first days of January; that year is the one before."""
    y = int(end[:4])
    return y - 1 if end[5:7] == "01" and int(end[8:10]) <= 7 else y


def _fy(y: int) -> str:
    return f"FY{y % 100:02d}"


def crore(x: float) -> str:
    """An amount in the market's own words: ₹1,23,456 crore, or $123,456 million."""
    from .money import sym, unit
    from .workspace import _grp
    return f"{sym()}{_grp(x)} {unit()}" if abs(x) >= 100 else f"{sym()}{x:,.1f} {unit()}".replace(f"{sym()}-", f"−{sym()}")


@dataclass
class History:
    """What could be used out of the filings: a run of full years with balance sheets, and any profit accounts before them."""
    kind: str
    years: List[int]
    ends: List[str]
    items: List[Dict[str, float]]
    ties: List[List[Tuple[str, float, float]]]
    early: List[Tuple[int, float, float]]          # year, sales or income, profit
    left_out: List[str] = field(default_factory=list)
    why_none: str = ""                             # what was wrong with the latest year, when no year can be used
    links: Dict[int, Optional[float]] = field(default_factory=dict)      # sales against the year before, counted the same way; None where they cannot be compared
    breaks: Dict[int, str] = field(default_factory=dict)                 # the first year counted in a new way, and what changed
    since: Optional[int] = None                    # ratios are averaged only from here on, when the way of counting changed too much

    @property
    def lo(self) -> int:
        """Where the last three comparable years start."""
        first = next((k for k, y in enumerate(self.years) if self.since is None or y >= self.since), len(self.years) - 1)
        return max(first, len(self.years) - 3)


def _basis(rec: Dict, h: "History") -> None:
    """Which years can be held against each other. A company that sells or splits off a business leaves it out of the new year's sales but not out of last year's filing."""
    ys = {year_of(y["end"]): y for y in rec["years"]}
    sales = {**{y: s for y, s, _ in h.early}, **{y: (i["revenue"] if h.kind == "ordinary" else i["income"]) for y, i in zip(h.years, h.items)}}
    for y in sorted(sales):
        if y - 1 not in sales:
            continue
        p0, p, now, then = ys[y - 1]["P"], ys[y]["P"], ys[y].get("was") or sales[y], sales[y - 1]
        out0, out = (q.get("ProfitLossFromDiscontinuedOperationsAfterTax") or 0.0 for q in (p0, p))
        link = now / then if then > 0 else None
        if h.kind == "ordinary" and out and not out0 and link and "amended" not in ys[y - 1] and (abs(out) > 0.05 * abs(p.get("ProfitLossForPeriod") or 0.0) or link < 0.9):
            h.breaks[y] = f"From {_fy(y)} its sales leave out a business it sold or split off. The year before still includes it, so the two cannot be compared."
            if link < 0.85:
                h.since = y
            link = None
        h.links[y] = link
    if rec.get("break"):
        h.since = rec["from"]
        h.breaks = {next((y for y in sorted(ys) if ys[y].get("was")), rec["from"]): rec["break"]}


def history(rec: Dict) -> History:
    kind, run, early, out, why = rec["kind"], [], [], [], ""
    rows = [(year_of(y["end"]), y) for y in rec["years"]]
    for y, r in rows:
        if r["days"] and not 350 <= r["days"] <= 380:
            out.append(f"{_fy(y)} is left out: that filing covers {r['days']} days, not a year")
            run = []; early = []
            continue
        try:
            it, ties = ordinary(r["P"], r["B"]) if kind == "ordinary" else lender(kind, r["P"], r["B"])
        except Unusable as e:
            why = str(e)
            if run:
                out.append(f"{_fy(run[0][0])}{f' to {_fy(run[-1][0])}' if len(run) > 1 else ''} {'are' if len(run) > 1 else 'is'} left out, because in {_fy(y)} {why}")
            run = []
            sales = r["P"].get("RevenueFromOperations") if kind == "ordinary" else r["P"].get("Income") or r["P"].get("RevenueFromOperations")
            pat = next((r["P"][k] for k in ("ProfitLossAfterTaxesMinorityInterestAndShareOfProfitLossOfAssociates", "ProfitOrLossAttributableToOwnersOfParent", "ProfitLossForPeriod", "ProfitLossForThePeriod") if r["P"].get(k)), None)
            if sales and pat is not None and (not early or early[-1][0] == y - 1):
                early.append((y, sales, pat))
            else:
                early = [(y, sales, pat)] if sales and pat is not None else []
            continue
        if run and run[-1][0] != y - 1:
            run = []; early = []
        if not run and early and early[-1][0] != y - 1:
            early = []
        run.append((y, r["end"], it, ties))
    h = History(kind, [x[0] for x in run], [x[1] for x in run], [x[2] for x in run], [x[3] for x in run], early, out, why if not run else "")
    _basis(rec, h)
    return h


@dataclass
class Auto:
    rec: Dict
    h: History
    project: Optional[Project] = None
    bv0: float = 0.0
    drivers: Dict[str, List[float]] = field(default_factory=dict)
    vi: object = None
    notes: Dict[str, str] = field(default_factory=dict)
    reason: Optional[str] = None                   # why there is no value
    caveats: List[str] = field(default_factory=list)

    @property
    def engine(self) -> str:
        return "none" if self.vi is None else "fcff" if self.project else "equity"


def _beta(m: Dict, notes: Dict[str, str], idx: str = "Nifty 50") -> float:
    if m.get("beta") is None:
        notes["beta"] = f"1.0, the market's own. The shares have traded for {m.get('weeks', 0)} weeks, too few to measure how they move with the {idx}."
        return 1.0
    raw, adj = m["beta"], 0.67 * m["beta"] + 0.33
    b = round(_clamp(adj, 0.6, 1.8), 2)
    notes["beta"] = f"Measured {raw:.2f} against the {idx} over {m['weeks']} weeks, then moved a third of the way to 1 because measured betas drift there: {adj:.2f}." + (
        f" Held at {b:.2f}, the {'least' if b > adj else 'most'} we allow." if abs(b - adj) > 0.006 else "")
    return b


def _market(rec: Dict, end: str, notes: Dict[str, str]) -> Tuple[float, float]:
    """(years from the balance sheet to the price, dividends a share that left in between)."""
    m, e = rec["m"], dt.date.fromisoformat(end)
    roll = (dt.date.fromisoformat(m["date"]) - e).days / 365
    div = [d for d in m["divs"] if dt.date.fromisoformat(d[0]) > e]
    notes["roll_forward"] = f"From the balance sheet of {e.day} {e:%B %Y} to the price date."
    notes["dividends"] = f"Went ex-dividend since: {_list([f'₹{v:g}' for _, v in div])}." if div else "None went ex-dividend since."
    notes["shares"] = (f"{m['shares']:,.2f} million shares outstanding on {dt.date.fromisoformat(m['shares_date']).day} {dt.date.fromisoformat(m['shares_date']):%B %Y}, every class added up, from {m.get('shares_src') or 'its latest SEC report'}. Options and units not yet turned into shares are not in it."
                       if rec.get("cc") == "US" else None) or f"{m['shares']:,.2f} crore shares listed on the exchange on {dt.date.fromisoformat(m['date']).day} {dt.date.fromisoformat(m['date']):%B %Y}. Options and warrants not yet turned into shares are not in it."
    return max(0.0, roll), sum(v for _, v in div)


def _share_check(rec: Dict, h: History, a: Auto) -> None:
    """New shares sold after the balance sheet bring money the balance sheet does not show."""
    m, last = rec["m"], rec["years"][-1]
    cap = last["B"].get("EquityShareCapital") or last["B"].get("Capital") or last["B"].get("ShareCapital")
    if not (cap and m.get("face") and m.get("shares")):
        return
    then = cap / m["face"]
    if m["splits"]:
        then_adj = 1.0
        for d, r, t in m["splits"]:
            if d > last["end"] and "onus" in t:
                then_adj /= r
        then *= then_adj
    grow = m["shares"] / then - 1
    if 0.03 < grow < 20:
        a.caveats.append(f"The exchange lists {_pc(grow, 0)} more shares than the last balance sheet counts. If they were sold for new money, that money is not in this model and the value is too low.")
    elif grow < -0.03 and grow > -0.95:
        a.caveats.append(f"The exchange lists {_pc(-grow, 0)} fewer shares than the balance sheet counts. Some may be unlisted, partly paid or of another class, so the value a share may be too high.")


def model(rec: Dict) -> Auto:
    h = history(rec) if rec["years"] else History(rec.get("kind") or "none", [], [], [], [], [])
    a = Auto(rec, h)
    m = rec.get("m")
    if not rec["years"] and rec.get("cc") == "US":
        a.reason = rec.get("why") or (f"Its accounts are those of {'an' if rec['finance'][0] in 'aeiou' else 'a'} " + rec["finance"] + ", which need a model of their own. Its figures are not modelled yet." if rec.get("finance") else
                                      "The SEC holds no full-year 10-K figures for it in the standard form.")
        return a
    if not rec["years"]:
        since = dt.date.fromisoformat(rec["listed"])
        it = rec.get("interim")
        ptt = rec.get("ptt")
        if ptt and not it:
            d = dt.date.fromisoformat(ptt["since"])
            a.reason = (f"It is listed on BSE, and since {d.day} {d:%B %Y} it has also traded on the NSE under the NSE's “permitted to trade” route. "
                        "That route leaves its listing, and its results, with BSE: it files nothing with the NSE. BSE's files cannot be read "
                        "automatically here, so no model is built. Its accounts are on Screener and BSE.")
        elif since >= dt.date(2026, 1, 1) and it:
            a.reason = (f"It joined the NSE's main board on {since.day} {since:%B %Y}, and has filed results there for part of a year, to "
                        f"{dt.date.fromisoformat(it['end']).day} {dt.date.fromisoformat(it['end']):%B %Y}, but no full year yet. Its model builds itself from its first full year, "
                        "due by the end of May 2027. Until then the page shows net worth a share from that latest balance sheet.")
        elif since >= dt.date(2026, 1, 1):
            a.reason = (f"It joined the NSE's main board on {since.day} {since:%B %Y} and has filed no results with the NSE since. Its model builds itself from its first full year filed with the NSE. "
                        "Until then its accounts are in its offer document or, if it was listed on BSE before, on BSE and Screener: BSE's files cannot be read automatically here.")
        else:
            a.reason = "Its results are filed with BSE, not with the NSE in its standard form, and BSE's files cannot be read automatically here. Its accounts are on Screener and BSE."
        return a
    if not h.years:
        a.reason = f"No model can be built: in the last year on file, {h.why_none}." if h.why_none else "Its latest yearly filing does not cover twelve months, so there is no full year to build on."
        return a
    if h.ends[-1] < "2025-09-30":
        a.reason = f"The last full year it filed is {_fy(h.years[-1])}. That is too old to value it on."
        return a
    if not m or not m.get("shares"):
        a.reason = rec.get("why") or "It has not traded in the last two years, so there is no price to compare with."
        return a
    if (dt.date.today() - dt.date.fromisoformat(m["date"])).days > 45:
        a.caveats.append(f"The shares last traded on {dt.date.fromisoformat(m['date']).day} {dt.date.fromisoformat(m['date']):%B %Y}.")
    if h.kind == "life":
        a.reason = "Life insurers are valued on the profit locked inside policies already sold (embedded value). Companies publish that outside these filings, so a value from net worth alone would mislead."
        return a
    (_industrial if h.kind == "ordinary" else _financial)(a)
    if a.vi is not None:
        _share_check(rec, h, a)
        if len(h.years) == 1:
            a.caveats.insert(0, f"{_fy(h.years[0])} is the only full year it has filed. Nothing about how it grows or swings can be measured, so this model stands on one year and on what is usual elsewhere.")
        elif len(h.years) < 4 and a.engine == "fcff":
            a.caveats.append(f"Only {len(h.years)} years have full statements, so the averages rest on little.")
        a.caveats += h.left_out
    return a


# ---------------------------------------------------------------- industrial companies
def _industrial(a: Auto) -> None:
    rec, h, m = a.rec, a.h, a.rec["m"]
    K = rules(rec)
    its, n = h.items, len(h.years)
    L: Dict[str, List[float]] = {k: [i[k] for i in its] for k in its[0] if k not in ("cfi", "cff", "staff", "other_opex", "being_built")}
    L["cogs"], L["sga"] = [i["cogs"] + i["other_opex"] for i in its], [i["staff"] for i in its]
    L["other_investing"] = [i["cfi"] + i["capex"] for i in its]
    chg = [its[0]["cfo"] + its[0]["cfi"] + its[0]["cff"]] + [its[k]["cash"] - its[k - 1]["cash"] for k in range(1, n)]
    L["other_financing"] = [chg[k] - (its[k]["cfo"] + its[k]["cfi"] + its[k]["net_borrowings"] - its[k]["dividends_paid"]) for k in range(n)]
    hist = build_historical(h.years, L)
    s, r, note = hist_driver_series(hist), hist.r, a.notes
    lo = h.lo                                                       # the last three years, or fewer where the way of counting changed
    span = f"{_fy(h.years[lo])} to {_fy(h.years[-1])}"
    if n - lo == 1:     # rates on opening balances have no opening balance to use, so the closing one stands in
        for k, top, base in (("dep_rate", r["depreciation"][-1], r["net_ppe"][-1]), ("interest_rate", r["interest_expense"][-1], r["total_debt"][-1]), ("cash_yield", r["other_income"][-1], r["cash"][-1] + r["investments"][-1])):
            s[k] = [None] * (n - 1) + [top / base if base else None]
        span = _fy(h.years[-1])
    last3 = lambda k: [v for v in s[k][lo:] if v is not None]
    avg = lambda k, d=0.0: statistics.fmean(last3(k)) if last3(k) else d
    d: Dict[str, List[float]] = {}

    sales = [x[1] for x in h.early] + r["revenue"]
    ys = [x[0] for x in h.early] + h.years
    links = [(y, h.links.get(y)) for y in ys[1:]]
    grew = [(y, x) for y, x in links if x and x > 0]                # years whose sales can be held against the year before
    lone = not grew
    cagr = K.g_long if lone else math.prod(x for _, x in grew) ** (1 / len(grew)) - 1
    latest = K.g_long if lone else grew[-1][1] - 1
    raw = (cagr + latest) / 2
    g0 = _clamp(raw, 0.0, 0.20)
    g5 = (g0 + K.g_long) / 2
    keep = (1 - K.tax) * (1 - avg("cogs_pct") - avg("sga_pct") - statistics.fmean(r["depreciation"][i] / r["revenue"][i] for i in range(lo, n)))
    working = [r["net_ppe"][i] - its[i]["being_built"] for i in range(n)]            # plant that already earns
    need = statistics.fmean((working[i] + r["nwc"][i]) / r["revenue"][i] for i in range(lo, n))
    fund = max(0.03, keep / (need - keep)) if keep > 0 and need > keep else None
    held = fund is not None and fund < max(g0, g5)
    d["revenue_growth"] = [min(x, fund) if held else x for x in _line(g0, g5)]
    g5 = d["revenue_growth"][-1]
    many, like = len(grew) > 1, bool(h.breaks)
    note["revenue_growth"] = ("Only one year is on file, so growth cannot be measured." if len(ys) == 1 else "No two years on file count sales the same way, so growth cannot be measured.") + f" We use {_pc(K.g_long, 0)} a year, a little under the growth of the whole economy." + (f" It is held to {_pc(fund)}, about what its own profit can pay for." if held else "") if lone else (
        f"{'Counted the same way, sales' if like else 'Sales'} grew {_pc(cagr)} a year {f'over {len(grew)} years' if len(grew) < len(links) else f'from {_fy(ys[0])} to {_fy(ys[-1])}'} and {_pc(latest)} in {'the last of those years' if grew[-1][0] == ys[-1] else _fy(grew[-1][0])}. " if many else f"Sales grew {_pc(latest)} in {_fy(grew[-1][0])}, the only year we can measure. ") + (
        f"We start {'halfway between the two' if many else 'there'}, at {_pc(g0)}" if raw == g0 else f"We start at {_pc(g0)}, the {'least' if raw < 0 else 'most'} the rules allow") + f", and move halfway to {_pc(K.g_long, 0)} by {_fy(h.years[-1] + N)}, a little under the growth of the whole economy." + (
        f" Then we hold it to {_pc(fund)}, {'the most its own profit can pay for' if fund > 0.03 else 'about the rate of inflation'}: ₹100 of sales ties up ₹{need * 100:.0f} in plant, stock and dues and leaves ₹{keep * 100:.0f} after tax, and the model raises no new money." if held else "")

    for k, what in (("cogs_pct", "Materials and running costs"), ("sga_pct", "Staff cost")):
        v = avg(k)
        d[k] = _path(s[k][-1], v)
        note[k] = f"{what} took {_pc(s[k][-1])} of sales last year and averaged {_pc(v)} over {span}. We move from the one to the other in five steps." if n - lo > 1 else f"{what} took {_pc(v)} of sales in {span}. We hold that."
        if k == "sga_pct" and rec.get("cc") == "US" and not any(r["sga"]):
            note[k] = "US companies do not report staff cost on its own line. It is inside the costs above, so it is nil here."
    v = _clamp(avg("dep_rate", 0.08), 0.02, 0.50)
    d["dep_rate"] = [v] * N
    note["dep_rate"] = f"The average over {span}." if v == avg("dep_rate") else f"Held at {_pc(v)}, inside the 2% to 50% the rules allow."
    # What a rupee of sales needs. Reported capital spending comes in bursts, so the forecast buys what keeps assets at this share.
    plant = [r["net_ppe"][i] / r["revenue"][i] for i in range(n)]
    p1 = statistics.fmean(working[i] / r["revenue"][i] for i in range(lo, n))
    want = [plant[-1]] + _path(plant[-1], p1)
    grown = d["revenue_growth"]
    d["capex_pct"] = [max(want[t] * v / (1 + grown[t]), want[t + 1] - want[t] * (1 - v) / (1 + grown[t])) for t in range(N)]
    note["capex_pct"] = f"Enough to replace what wears out, always, and to keep plant in step with sales, at the {_pc(p1, 0)} of a year's sales it averaged over {span} (last year {_pc(plant[-1], 0)}{', with plant still being built' if its[-1]['being_built'] > 0.05 * r['net_ppe'][-1] else ''}). It spent {_pc(avg('capex_pct'))} of sales a year in that time."
    for k, what in (("receivable_days", "Customers took"), ("inventory_days", "Stock lasted"), ("payable_days", "Suppliers waited")):
        d[k] = _path(s[k][-1] or 0.0, avg(k))
        note[k] = f"{what} {s[k][-1] or 0:.0f} days last year. We move that to {avg(k):.0f}, the average over {span}, in five steps." if max(s[k][-1] or 0, avg(k)) >= 0.5 else "Next to nothing on file, so next to nothing in the forecast."
    for k in ("other_ca_pct", "other_cl_pct"):
        d[k] = _path(s[k][-1] or 0.0, avg(k))
        note[k] = f"{_pc(s[k][-1] or 0)} of sales last year, moving to the average over {span}, {_pc(avg(k))}."
    rates = [x for x in s["tax_rate"][lo:] if x is not None and 0 < x < 0.6]
    t0 = _clamp(statistics.fmean(rates), 0.15, 0.35) if rates else K.tax
    d["tax_rate"] = _path(t0, K.tax)
    note["tax_rate"] = f"From {_pc(t0)}, {'the average it paid' if rates else 'the standard rate, as it paid none we can use'}, to {K.tax_note}."
    ir = avg("interest_rate", 0.09) if r["total_debt"][-1] > 0 else 0.09
    v = _clamp(ir, *K.ir)
    d["interest_rate"] = [v] * N
    note["interest_rate"] = "It owes nothing, so this is not used." if r["total_debt"][-1] <= 0 else f"Interest was {_pc(ir)} of opening debt on average." + ("" if v == ir else f" We hold it at {_pc(v)}, inside the {_pc(K.ir[0], 0)} to {_pc(K.ir[1], 0)} the rules allow.")
    cy = avg("cash_yield", 0.06)
    v = _clamp(cy, 0.0, 0.09)
    d["cash_yield"] = [v] * N
    note["cash_yield"] = f"Other income was {_pc(cy)} of opening cash and investments on average." + ("" if v == cy else f" We hold it at {_pc(v)}, because the rest is not interest.")
    pays = [x for x in s["payout"][lo:] if x is not None]
    po = _clamp(statistics.fmean(pays), 0.0, 1.0) if pays else 0.0
    d["payout"] = [po] * N
    note["payout"] = f"It paid out {_pc(po, 0)} of profit on average over {span}. This moves cash, not the value."
    d["net_borrowing"], d["associates_payout"] = [0.0] * N, [0.0] * N
    note["net_borrowing"] = "Debt is held where it is. If cash runs below zero in the forecast, the checks say so."
    note["associates_payout"] = "Associates are added at book value, so nothing is taken from their profit here."

    beta = _beta(m, note, K.index)
    ke = K.rf + beta * K.erp
    kd = _clamp(ir, *K.kd)
    roll, dps = _market(rec, h.ends[-1], note)
    vi = ValuationInputs(K.rf, beta, K.erp, kd, K.g_forever, m["price"], m["shares"], mid_year=True, roll_forward_years=roll, dividends_since_valuation_date=dps, ronic=0.2, fade_years=10, fade_return_floor=True)
    w = wacc(vi, r["total_debt"][-1], K.tax)[0]
    vi.terminal_growth = round(max(0.02, min(K.g_forever, w - SPREAD, g5)), 4)
    used = [r["equity"][i] + r["total_debt"][i] - r["cash"][i] - r["investments"][i] for i in range(lo, n)]
    ebit = r["ebit"][lo:]
    roce = statistics.fmean(e * (1 - K.tax) / u for e, u in zip(ebit, used) if u > 0) if any(u > 0 for u in used) else 0.4
    vi.ronic = round(_clamp((w + roce) / 2, w + 0.005, max(0.20, w + 0.005)), 3)
    vi.fade_return_cap = round(max(roce, vi.ronic), 4)
    note["risk_free_rate"], note["equity_risk_premium"] = K.rf_note, K.erp_note
    note["pre_tax_cost_of_debt"] = f"What it pays on its debt, {_pc(ir)}, kept between {_pc(K.kd[0], 1 if K.kd[0] * 1000 % 10 else 0)} and {_pc(K.kd[1], 0)}." if r["total_debt"][-1] > 0 else "It owes nothing today. This is the rate a sound company would pay."
    note["terminal_growth"] = f"{_pc(K.g_forever, 0)}, kept below the riskless rate." if vi.terminal_growth == K.g_forever else (f"{_pc(vi.terminal_growth)}, no more than the forecast reaches by {_fy(h.years[-1] + N)}." if vi.terminal_growth == round(g5, 4) else f"{_pc(vi.terminal_growth)}: with a cost of capital of {_pc(w)}, a higher rate would let the far future swamp the rest.")
    note["ronic"] = f"Its business earned {_pc(roce)} after tax on the capital in use. New money is assumed to earn halfway between that and the {_pc(w)} it costs, never above 20%, because rivals follow high returns."
    note["fade_years"] = "Growth and returns settle over the ten years after the forecast. In those years new money earns at most what the business earns on its capital now, and never less than it costs, since a company can stop investing."
    a.project = Project(rec["name"], rec["sym"], "USD" if rec.get("cc") == "US" else "INR", "million" if rec.get("cc") == "US" else "crore", hist, Drivers(d), vi, notes=note)
    a.drivers, a.vi = d, vi

    # A lending arm pays its interest inside operating costs, so the cash flows already bear it. Its borrowings must not come off the value a second time.
    B, L = rec["years"][-1]["B"], its[-1]
    book = (B.get("LoansNoncurrent") or 0.0) + (B.get("LoansCurrent") or 0.0)
    debt = L["short_term_debt"] + L["long_term_debt"]
    if book > 0.15 * (B.get("Assets") or 1e18) and debt > 0 and L["interest_expense"] < 0.05 * debt:
        vi.lending_debt = round(min(debt, 0.85 * book), 1)
        a.notes["lending"] = (f"It lends: {crore(book)} of loans given. The interest it pays to fund them is among its costs, not on the interest line, so up to 85% of the loan book "
                           f"({crore(vi.lending_debt)}) of its borrowings is not taken off again. The other 15% stands for the lending arm’s own capital.")
        a.caveats.append("It has a lending arm, valued here inside the business. Analysts often value such an arm on its own, as a lender.")

    # Minority holders in subsidiaries own a share of the profit, which can be worth far more than the books say.
    share = [r["nci_share_of_profit"][i] / r["net_income"][i] for i in range(h.lo if h.since else 0, n) if r["net_income"][i] > 0][-3:]
    mine = rec["minority"] if rec.get("minority") else _clamp(statistics.fmean(share), 0.0, 0.9) if share else 0.0
    if mine > 0.02:
        try:
            res = run_dcf(forecast(hist, a.project.drivers), vi)
            all_of_it = res.enterprise_value - res.net_debt + res.investments_in_associates
            vi.other_debt_like = round(max(0.0, mine * all_of_it - res.minority_interest), 1)
        except ValueError:
            pass
        a.notes["minority"] = f"Minority holders in its subsidiaries earned {_pc(mine)} of the profit over {span}, so they are given that share of the value."

    if its[-1]["being_built"] > 0.25 * r["net_ppe"][-1]:
        a.caveats.append(f"{crore(its[-1]['being_built'])} of plant is still being built and earns nothing yet. The rules count its cost but cannot see what it will bring in.")
    a.caveats += h.breaks.values()
    em = [r["ebitda"][i] / r["revenue"][i] for i in range(n) if h.since is None or h.years[i] >= h.since]
    if max(em) - min(em) > 0.10:
        a.caveats.append(f"Its EBITDA margin has run from {_pc(min(em), 0)} to {_pc(max(em), 0)} in {len(em)} years. The forecast holds an average, and the value turns on whether that average is right.")
    jumps = [(y, x - 1) for y, x in grew if not -0.3 < x - 1 < 0.6]
    if jumps:
        a.caveats.append(f"Sales {'rose' if jumps[-1][1] > 0 else 'fell'} {_pc(abs(jumps[-1][1]), 0)} in {_fy(jumps[-1][0])}, which usually means a purchase, a sale or a restart rather than ordinary growth.")
    if raw < 0:
        a.caveats.append("Sales have been shrinking. The rules assume they stop, which may be too kind.")
    if any(x < 0 for x in r["net_income"][-3:]):
        bad = [_fy(y) for y, x in zip(h.years, r["net_income"]) if x < 0]
        a.caveats.append(f"It made a loss in {_list(bad)}.")
    eb = statistics.fmean(r["ebitda"][lo:])
    if eb > 0 and r["total_debt"][-1] / eb > 5:
        a.caveats.append(f"It owes {r['total_debt'][-1] / eb:.0f} times a year's EBITDA. Small changes in the business move the shares a lot.")
    if rec.get("industry") in ("Realty",):
        a.caveats.append("Builders book sales when homes are handed over, so a year's sales say little about the next.")
    if rec.get("industry") in ("Metals & Mining", "Oil Gas & Consumable Fuels"):
        a.caveats.append("What it sells is priced by a world market. Three good years can sit at a peak, and the rules would carry them on for ever.")
    if rec["years"][-1]["aud"] == "U":
        a.caveats.append("The last filing is marked unaudited.")


# ---------------------------------------------------------------- banks, lenders, insurers
def _financial(a: Auto) -> None:
    rec, h, m, note = a.rec, a.h, a.rec["m"], a.notes
    its, n = h.items, len(h.years)
    bv = [i["equity"] for i in its]
    earned = [i["pat"] - (i.get("one_off") or 0.0) for i in its]         # a gain on buying a business below its net worth comes once
    roe = [earned[k] / bv[k - 1] if bv[k - 1] > 0 else None for k in range(1, n)]   # on opening net worth, as the forecast applies it
    roe = [x for x in roe if x is not None][-3:] if n > 1 else [earned[0] / bv[0]] if bv[0] > 0 else []
    if bv[-1] <= 0 or not roe:
        a.reason = "Its net worth is negative, so there is nothing for a return on net worth to apply to."
        return
    K = rules(rec)
    beta = _beta(m, note, K.index)
    ke = K.rf + beta * K.erp
    r_hist = statistics.fmean(roe)
    r0 = _clamp(r_hist, 0.0, 0.35)
    lr = round((r0 + ke) / 2, 3)
    roe_path = _line(r0, (r0 + lr) / 2)
    end = dt.date.fromisoformat(m["date"])
    ttm = sum(v for d, v in m["divs"] if (end - dt.date.fromisoformat(d)).days < 365)
    pay0 = _clamp(ttm * m["shares"] / its[-1]["pat"], 0.0, 1.0) if its[-1]["pat"] > 0 else 0.0
    pay = [max(pay0, 1 - 0.20 / x) if x > 0.20 else pay0 for x in roe_path]
    roll, dps = _market(rec, h.ends[-1], note)
    span = _fy(h.years[-1]) if len(roe) == 1 else f"{_fy(h.years[-len(roe)])} to {_fy(h.years[-1])}"
    note["roe"] = f"It earned {_pc(r_hist)} on {'opening' if n > 1 else 'closing'} net worth {'over ' if len(roe) > 1 else 'in '}{span}." + ("" if r0 == r_hist else f" We start at {_pc(r0)}, the {'most' if r0 < r_hist else 'least'} the rules allow.") + f" We move a quarter of the way to the {_pc(ke)} shareholders ask for by {_fy(h.years[-1] + N)}, and half the way in the ten years after."
    note["payout"] = (f"Dividends of the last twelve months, ₹{ttm:g} a share, are {_pc(pay0, 0)} of the profit of {_fy(h.years[-1])}." if ttm else "It paid no dividend in the last twelve months.") + (" Raised where needed, so net worth never grows more than 20% a year." if pay != [pay0] * N else "")
    note["risk_free_rate"], note["equity_risk_premium"] = K.rf_note, K.erp_note
    note["long_run_roe"] = f"Halfway between the {_pc(r0)} it earns now and the {_pc(ke)} shareholders ask for. High returns draw rivals, and poor ones draw repairs."
    g = round(max(0.02, min(K.g_forever, ke - SPREAD, lr * 0.8)), 4)
    note["terminal_growth"] = f"{_pc(K.g_forever, 0)}, kept below the riskless rate." if g == K.g_forever else f"{_pc(g)}, held down so that growth never needs more than its profit can fund."
    a.bv0, a.drivers = bv[-1], {"roe": roe_path, "payout": pay}
    a.vi = eqm.EquityInputs(K.rf, beta, K.erp, g, lr, m["price"], m["shares"], roll, dps)
    if r_hist <= 0:
        a.caveats.append("It has lost money on average, so the forecast starts from no profit at all.")
    gains = [(y, i["one_off"]) for y, i in zip(h.years[-len(roe):], its[-len(roe):]) if i.get("one_off")]
    if gains:
        a.caveats.append(f"Profit in {_list([_fy(y) for y, _ in gains])} includes {_list([crore(g) for _, g in gains])} gained on buying a business for less than its net worth. It comes once, so the return on net worth leaves it out.")
    if min(roe) < max(roe) - 0.08:
        a.caveats.append(f"Its return on net worth has run from {_pc(min(roe))} to {_pc(max(roe))}. The forecast starts from the average.")
    a.caveats.append({"bank": "Loan losses are not forecast one by one. A bank with bad loans it has not yet admitted to will look better here than it is.",
                      "nbfc": "It is valued on net worth and the return on it, which suits lenders. If it mostly earns fees, or holds shares in other companies, read the result with care.",
                      "general": "Insurance profit swings with claims and with markets. Two or three years say little about the average."}[h.kind])
    if len(roe) < 2 and n > 1:
        a.caveats.append("Only one year's return can be measured, because older filings carry no balance sheet.")
