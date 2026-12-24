"""The company in one minute: what a reader wants to know before opening a model.

Four things, all worked out from reported figures and never judged by hand:

    minute    a few yearly series, each with one line that says what it did
    hundred   where every 100 rupees that came in went, in the first year on file and in the last
    health    plain questions with a yes or a no, the figure behind it, and the rule that decides
    outlook   what the model expects one, three and five years out, beside what happened before

and one that belongs to the valuation:

    sale      what the shares are worth if someone buys the whole business in ten years at N times its profit

Each kind of company is first put into one common row a year (`ordinary_rows`, `lender_rows`), so a hand-made model and an
automatic one go through the same rules. `health` never adds its answers into a score: the questions do not weigh the same.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

TAX = 0.2517        # the ordinary company rate, used to put every company's return on capital on the same footing


# ---------------------------------------------------------------- words and small sums
def _fy(y: int) -> str:
    return f"FY{y % 100:02d}"


def _pc(x: float, d: int = 1) -> str:
    return f"{x * 100:.{d}f}%".replace("-", "−")


def _crore(x: float) -> str:
    from .auto import crore
    return crore(x)


def _list(xs: Sequence[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _count(n: int) -> str:
    return "the only year on file" if n == 1 else "both years on file" if n == 2 else f"all {n} years on file"


def _r(x: Optional[float], d: int = 6) -> Optional[float]:
    return None if x is None or x != x or x in (float("inf"), float("-inf")) else round(float(x), d)


def _beats(a: float, b: float, d: int = 3) -> bool:
    """At least as good at the precision that is printed, so 18.8% never fails against 18.8%."""
    return round(a, d) >= round(b, d)


def early_profit(P: Dict[str, float], owners: float) -> float:
    """Profit for the year of an older filing. Some companies typed it wrong, so it has to agree with another line first."""
    said, tax = P.get("ProfitLossForPeriod"), P.get("TaxExpense") or 0.0
    before, assoc, gone = (P.get(k) or 0.0 for k in ("ProfitBeforeTax", "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod", "ProfitLossFromDiscontinuedOperationsAfterTax"))
    whole = owners + (P.get("ProfitOrLossAttributableToNonControllingInterests") or 0.0)
    near = lambda a, b: abs(a - b) <= max(1.0, 0.02 * abs(b))
    if before > 0 and not -0.5 < tax / before < 1.0 and owners > 0 and not near(said or 0.0, whole):
        return whole                    # the tax line itself is mistyped, so it cannot vouch for the profit
    ways = [whole] + ([before - tax, before - tax + assoc, before - tax + gone, before - tax + assoc + gone] if before else [])
    if said is not None and any(near(said, w) for w in ways):
        return said
    return whole


def growth(first: float, last: float, years: int) -> Optional[float]:
    """Compound yearly growth, or None where it means nothing."""
    return (last / first) ** (1 / years) - 1 if years > 0 and first and first > 0 and last and last > 0 else None


@dataclass
class Basis:
    """Which years count sales the same way: growth of each year on the one before (None where they do not), where the counting changed, and since when shares of sales compare."""
    links: Dict[int, Optional[float]] = field(default_factory=dict)
    breaks: Dict[int, str] = field(default_factory=dict)
    since: Optional[int] = None
    part: bool = False              # some of the group's profit belongs to minority holders


def chain(links: Dict[int, Optional[float]], years: Sequence[int]) -> Tuple[Optional[float], int]:
    """Yearly growth over the years that can be compared, and how many there are."""
    x = [links[y] for y in years if links.get(y) and links[y] > 0]
    return (math.prod(x) ** (1 / len(x)) - 1, len(x)) if x else (None, 0)


def like_for_like(outlook: Dict, links: Dict[int, Optional[float]]) -> None:
    """Restate how fast sales grew so far, leaving out any spell that crosses a change in how they are counted."""
    last = outlook["years"][outlook["n_hist"] - 1]
    row = next((r for r in outlook["rows"] if r["label"] == "Sales"), None)
    if row:
        spell = lambda n: [links.get(y) for y in range(last - n + 1, last + 1)]
        row["past"] = [{"n": n, "g": _r(math.prod(spell(n)) ** (1 / n) - 1)} for n in sorted({1, 3, outlook["n_hist"] - 1}) if 1 <= n < outlook["n_hist"] and all(x and x > 0 for x in spell(n))]


def _pace(v: Sequence[Tuple[int, Optional[float]]]) -> str:
    v = [(y, x) for y, x in v if x is not None]
    if len(v) < 2:
        return "The only year on file"
    g = growth(v[0][1], v[-1][1], v[-1][0] - v[0][0])
    if g is None:                       # it started, or ended, at nothing or less: no yearly pace to speak of
        y, x = v[0] if v[0][1] <= 0 else v[-1]
        return f"{'None' if abs(x) < 0.005 else 'Below zero'} in {_fy(y)}"
    return f"{'Up' if g >= 0 else 'Down'} {_pc(abs(g))} a year since {_fy(v[0][0])}" if abs(g) >= 0.0005 else f"Where it was in {_fy(v[0][0])}"


def _losses(v: Sequence[Tuple[int, Optional[float]]]) -> List[int]:
    return [y for y, x in v if x is not None and x < 0]


# ---------------------------------------------------------------- one row a year, the same for every source
def ordinary_rows(years: Sequence[int], items: Sequence[Dict[str, float]], balance: Optional[Sequence[Dict[str, float]]] = None) -> List[Dict]:
    """From `filings.ordinary` items. `balance` is the balance sheet as filed, for the two totals the items do not keep."""
    out = []
    for k, (y, i) in enumerate(zip(years, items)):
        b = (balance or [{}] * len(items))[k]
        pat = i["revenue"] - i["cogs"] - i["sga"] - i["depreciation"] + i["other_income"] - i["interest_expense"] + i["share_of_associates"] - i["exceptional_items"] - i["tax_expense"]
        out.append(dict(y=y, sales=i["revenue"], other_income=i["other_income"], associates=i["share_of_associates"], goods=i["cogs"], staff=i["staff"], running=i["other_opex"], wear=i["depreciation"],
                        interest=i["interest_expense"], one_off=i["exceptional_items"], tax=i["tax_expense"], pat=pat, ebitda=i["revenue"] - i["cogs"] - i["sga"],
                        ebit=i["revenue"] - i["cogs"] - i["sga"] - i["depreciation"], cfo=i["cfo"], capex=i["capex"], debt=i["short_term_debt"] + i["long_term_debt"] + i["lease_liabilities"], loans=i["short_term_debt"] + i["long_term_debt"],
                        liquid=i["cash"] + i["investments"], equity=i["equity"], due_in=b.get("CurrentAssets") or None, due_out=b.get("CurrentLiabilities") or None))
    return out


def project_rows(p) -> List[Dict]:
    """From a company researched by hand: the standard layout, with staff and materials taken from the reported lines."""
    r, H, out = p.hist.r, p.hist.n_hist, []
    for k in range(H):
        y = p.hist.years[k]
        pl = (p.reported.data[y].get("profit_and_loss") or {}) if p.reported else {}
        staff = pl.get("employee_benefits")
        near = staff is not None and 0 <= staff <= r["sga"][k]
        pat = r["net_income"][k]
        inn = r["cash"][k] + r["receivables"][k] + r["inventory"][k] + r["other_current_assets"][k]
        owed = r["payables"][k] + r["other_current_liabilities"][k] + r["short_term_debt"][k]
        out.append(dict(y=y, sales=r["revenue"][k], other_income=r["other_income"][k], associates=r["share_of_associates"][k], goods=r["cogs"][k], staff=staff if near else 0.0,
                        running=r["sga"][k] - (staff if near else 0.0), wear=r["depreciation"][k], interest=r["interest_expense"][k], one_off=r["exceptional_items"][k], tax=r["tax_expense"][k], pat=pat,
                        ebitda=r["ebitda"][k], ebit=r["ebit"][k], cfo=r["cfo"][k], capex=r["capex"][k], debt=r["total_debt"][k], loans=r["total_debt"][k] - r["lease_liabilities"][k], liquid=r["cash"][k] + r["investments"][k], equity=r["equity"][k],
                        due_in=inn, due_out=owed))
    return out


def lender_rows(kind: str, years: Sequence[int], items: Sequence[Dict], filed: Sequence[Dict[str, float]]) -> List[Dict]:
    """From `filings.lender` items; tax and bad loans come straight from the filed profit and loss account."""
    out = []
    for y, i, p in zip(years, items, filed):
        tax = p.get("TaxExpense") if kind in ("bank", "nbfc") else p.get("ProvisionForTax", p.get("ProvisionsForTaxes"))
        out.append(dict(y=y, income=i.get("income") or 0.0, interest=i.get("finance_cost") or 0.0, claims=i.get("claims") or 0.0, earned=i.get("earned") or 0.0, premium=i.get("premium") or 0.0,
                        running=i.get("opex") or 0.0, provisions=i.get("provisions") or 0.0, tax=tax or 0.0, pat=i["pat"], equity=i["equity"], assets=i.get("total_assets") or 0.0,
                        loans=i.get("loans") or 0.0, deposits=i.get("deposits") or 0.0, bad=p.get("NonPerformingAssets") if kind == "bank" else None,
                        whole=i["pat"] + (p.get("ProfitLossOfMinorityInterest") or 0.0)))     # the group's profit: the owners' part, with the minority holders' share added back
    return out


def bank_rows(h) -> List[Dict]:
    """From the bank researched by hand."""
    d, b, p = h.derived(), h.bs, h.pl
    return [dict(y=y, income=p["interest_earned"][k] + p["other_income"][k], interest=p["interest_expended"][k], claims=0.0, earned=0.0, premium=0.0, running=p["operating_expenses"][k],
                 provisions=p["provisions_and_contingencies"][k] - d["tax"][k], tax=d["tax"][k], pat=p["net_profit"][k], equity=d["equity"][k], assets=b["total"][k], loans=b["advances"][k],
                 deposits=b["deposits"][k], bad=None) for k, y in enumerate(h.years)]


# ---------------------------------------------------------------- the minute
def _series(key: str, title: str, pts: Sequence[Tuple[int, Optional[float]]], line: str, f: str = "n0", kind: str = "bars", other: Optional[Sequence[Optional[float]]] = None, names: Sequence[str] = ()) -> Dict:
    out = {"key": key, "title": title, "years": [y for y, _ in pts], "vals": [_r(v, 4) for _, v in pts], "f": f, "kind": kind, "line": line}
    if other is not None:
        out.update(other=[_r(v, 4) for v in other], names=list(names))
    return out


def _owes(x: Dict) -> str:
    """Borrowings are named on their own, because the exchange's form keeps leases in one line with other long-term dues."""
    hold = f"holds {_crore(x['liquid'])}"
    rest = x["debt"] - x["loans"]
    if x["debt"] < 0.5:
        return f"No debt, {hold}"
    if rest < 0.05 * x["debt"]:
        return f"Borrowed {_crore(x['debt'])}, {hold}"
    more = f"Also owes {_crore(rest)} in leases and other long-term dues"
    return f"Borrowed {_crore(x['loans'])}, {hold}. {more}" if x["loans"] >= 0.5 else f"No borrowings, {hold}. {more}"


def minute(kind: str, rows: Sequence[Dict], early: Sequence[Tuple[int, float, float]] = (), basis: Optional[Basis] = None) -> List[Dict]:
    """Four small charts. `early` is sales and profit of years whose filing had no usable balance sheet."""
    if not rows:
        return []
    L, n, basis = rows[-1], len(rows), basis or Basis()
    pat = [(y, p) for y, _, p in early] + [(x["y"], x["pat"]) for x in rows]
    bad = _losses(pat)
    earn = (f"A loss in {_list([_fy(y) for y in bad])}" if len(bad) < 4 else f"A loss in {len(bad)} of {len(pat)} years") if bad else _pace(pat)
    if kind == "ordinary":
        sales = [(y, s) for y, s, _ in early] + [(x["y"], x["sales"]) for x in rows]
        free = [(x["y"], x["cfo"] - x["capex"]) for x in rows]
        tot = sum(v for _, v in free)
        pace, first = _pace(sales), _series("sales", "Sales", sales, "")
        if basis.breaks:
            g, k = chain(basis.links, [y for y, _ in sales])
            pace = f"{'Up' if g >= 0 else 'Down'} {_pc(abs(g))} a year, like for like" if g is not None else "Not comparable year to year"
            first.update(breaks=list(basis.breaks), why=" ".join(basis.breaks.values()))
        first["line"] = pace
        return [first, _series("profit", "Net profit", pat, earn),
                _series("free", "Cash left after new plants", free, f"{_crore(abs(tot))} {'left over' if tot >= 0 else 'short'} {f'across {n} years' if n > 1 else 'in the year'}"),
                _series("debt", "Borrowings, against cash held", [(x["y"], x["loans"]) for x in rows], _owes(L), other=[x["liquid"] for x in rows], names=("Borrowings", "Cash and investments"))]
    worth = [(x["y"], x["equity"]) for x in rows]
    ret = [(rows[k]["y"], _roe(rows, k)) for k in range(1, n)]
    lent = rows[next((k for k, x in enumerate(rows) if x["loans"]), n):]        # an older form does not split loans out
    if L["loans"] and lent:
        pts, both = [(x["y"], x["loans"]) for x in lent], any(x["deposits"] for x in lent)
        first = _series("loans", "Loans, against deposits" if both else "Loans given", pts, _pace(pts), **(dict(other=[x["deposits"] for x in lent], names=("Loans", "Deposits")) if both else {}))
    elif any(x["premium"] for x in rows) and kind == "general":
        first = _series("premium", "Premium earned, against claims", [(x["y"], x["earned"]) for x in rows], _pace([(x["y"], x["earned"]) for x in rows]), other=[x["claims"] for x in rows], names=("Premium earned", "Claims"))
    else:
        first = _series("income", "Income", [(x["y"], x["income"]) for x in rows], _pace([(x["y"], x["income"]) for x in rows]))
    # The whole group's profit, as Screener and the company's headline show it; the owners' part is named under it
    whole = [(x["y"], x.get("whole") if x.get("whole") is not None else x["pat"]) for x in rows]
    if not any(abs(w - x["pat"]) > 0.01 * abs(x["pat"]) + 0.5 for (_, w), x in zip(whole, rows)):
        prof = _series("profit", "Net profit", pat, earn)
    else:
        prof = _series("profit", "Net profit", [(y, p) for y, _, p in early] + whole, earn + f". {_crore(L['pat'])} of it went to the company’s own shareholders in {_fy(L['y'])}")
    out = [first, prof, _series("worth", "Net worth", worth, _pace(worth))]
    good = [v for _, v in ret if v is not None]
    if good:
        out.append(_series("return", "Return on net worth", ret, f"{_pc(good[-1])} in {_fy(L['y'])}", "p1", "bars" if len(ret) < 2 else "line"))
    return out


def _roe(rows: Sequence[Dict], k: int) -> Optional[float]:
    base = (rows[k]["equity"] + rows[k - 1]["equity"]) / 2
    return rows[k]["pat"] / base if base > 0 else None


# ---------------------------------------------------------------- every 100 rupees
ORDINARY_PARTS = [("goods", "Materials and goods"), ("staff", "People"), ("running", "Everything else it runs on"), ("wear", "Wear and tear of its plants"), ("interest", "Interest"), ("one_off", "One-off charges"), ("tax", "Tax")]
LENDER_PARTS = {"bank": [("interest", "Interest to depositors and lenders"), ("running", "Running costs"), ("provisions", "Set aside for bad loans"), ("tax", "Tax")],
                "nbfc": [("interest", "Interest to its own lenders"), ("running", "Running costs"), ("provisions", "Set aside for bad loans"), ("tax", "Tax")],
                "general": [("claims", "Claims paid"), ("running", "Running costs and commission"), ("tax", "Tax")]}


def _split(kind: str, x: Dict) -> Optional[Dict[str, float]]:
    """One year's income and where it went, each as a share of 100. What is negative on one side moves to the other."""
    if kind == "ordinary":
        came = {"sales": x["sales"], "other": x["other_income"] + max(x["associates"], 0.0)}
        went = {k: x[k] for k, _ in ORDINARY_PARTS}
        went["rest"] = max(-x["associates"], 0.0)
    else:
        came = {"sales": x["income"], "other": 0.0}
        went = {k: x[k] for k, _ in LENDER_PARTS[kind]}
        went["rest"] = x["income"] - sum(went.values()) - x["pat"]         # minority shares, associates and the like
    for k, v in list(went.items()):
        if v < 0:
            came["other"] += -v
            went[k] = 0.0
    if came["other"] < 0:
        went["rest"] += -came["other"]
        came["other"] = 0.0
    base = came["sales"] + came["other"]
    if base <= 0:
        return None
    out = {k: v / base * 100 for k, v in went.items()}
    out.update(profit=x["pat"] / base * 100, from_sales=came["sales"] / base * 100)
    return out


def hundred(kind: str, rows: Sequence[Dict], since: Optional[int] = None) -> Optional[Dict]:
    if not rows or kind not in ("ordinary", *LENDER_PARTS):
        return None
    now = _split(kind, rows[-1])
    if not now or now["profit"] < -400:            # hardly any income: shares of it say nothing
        return None
    # compare with the first year whose lines are split the same way
    then = first = None
    for x in rows[:-1]:
        if since and x["y"] < since:
            continue
        t = _split(kind, x)
        if t and t["profit"] >= -400 and (t["rest"] < 5 or now["rest"] >= 5):
            then, first = t, x["y"]
            break
    names = (ORDINARY_PARTS + [("rest", "Its share of partners’ losses")]) if kind == "ordinary" else LENDER_PARTS[kind] + [("rest", "Other items")]
    parts = [{"key": k, "label": lab, "now": _r(now[k], 3), "then": _r(then[k], 3) if then else None} for k, lab in names if now[k] >= 0.05 or (then and then[k] >= 0.05)]
    return {"year": rows[-1]["y"], "first": first, "parts": parts, "profit": _r(now["profit"], 3), "profit_then": _r(then["profit"], 3) if then else None,
            "from_sales": _r(now["from_sales"], 3), "word": "sales" if kind == "ordinary" else "income"}


# ---------------------------------------------------------------- plain questions, a yes or a no
SHORT = {
    "Has it made a profit every year?": "a profit every year",
    "Does it keep more of each sale than it used to?": "margins",
    "Does its money earn more than investors ask for?": "the return on its money",
    "Does profit turn into cash?": "turning profit into cash",
    "Does the business pay for its own growth?": "paying for its own growth",
    "Can it pay its interest with ease?": "covering its interest",
    "Could it clear its debt in a few years?": "the size of its debt",
    "Can it meet the next year’s bills?": "the next year’s bills",
    "Does it earn more than its owners ask for?": "the return to its owners",
    "Is that return better than it used to be?": "a better return than before",
    "Do premiums cover claims and costs?": "covering claims with premiums",
    "Do running costs eat less of its income than before?": "running costs",
    "Is it setting aside less for bad loans?": "provisions for bad loans",
    "Are few of its loans bad?": "bad loans",
    "Is its cushion as thick as before?": "its cushion",
}


def _ask(group: str, q: str, ok: bool, a: str, rule: str) -> Dict:
    return {"group": group, "q": q, "short": SHORT[q], "ok": bool(ok), "a": a, "rule": rule}


def _versus(v: Sequence[Optional[float]]) -> Optional[Tuple[float, float]]:
    """The last figure, and the average of the ones before it."""
    past = [x for x in v[:-1] if x is not None]
    return (v[-1], sum(past) / len(past)) if v and v[-1] is not None and past else None


def health(kind: str, rows: Sequence[Dict], early: Sequence[Tuple[int, float, float]] = (), cost: Optional[float] = None, since: Optional[int] = None) -> List[Dict]:
    """`cost` is the model's cost of capital (of equity, for a lender); without a model that question is left out."""
    if not rows:
        return []
    L, n, out = rows[-1], len(rows), []
    fy, spell = _fy(L["y"]), f"over {n} years" if n > 1 else f"in {_fy(L['y'])}"
    pat = [(y, p) for y, _, p in early] + [(x["y"], x["pat"]) for x in rows]
    bad = _losses(pat)
    out.append(_ask("Profit", "Has it made a profit every year?", not bad, f"In {_count(len(pat))}" if not bad else f"It lost money in {_list([_fy(y) for y in bad])}" if len(bad) < 5 else f"It lost money in {len(bad)} of {len(pat)} years", "Passes when no year on file shows a loss."))
    if kind != "ordinary":
        return out + _lender_health(kind, rows, cost)
    keep = _versus([x["ebitda"] / x["sales"] if x["sales"] > 0 and (not since or x["y"] >= since) else None for x in rows])
    if keep:
        out.append(_ask("Profit", "Does it keep more of each sale than it used to?", _beats(*keep), f"{_pc(keep[0])} of sales in {fy}, against {_pc(keep[1])} on average before", "Operating profit before wear and tear (EBITDA), as a share of sales. Passes when the last year beats the average of the years before."))
    capital = L["equity"] + L["debt"]
    if cost is not None and capital > 0:
        ret = L["ebit"] * (1 - TAX) / capital
        out.append(_ask("Profit", "Does its money earn more than investors ask for?", _beats(ret, cost), f"It earned {_pc(ret)} after tax. They ask for {_pc(cost)}", "Operating profit after 25.2% tax, as a share of equity and debt. Passes when it beats the model’s cost of capital."))
    cfo, capex, earned = (sum(x[k] for x in rows) for k in ("cfo", "capex", "pat"))
    if any(x["cfo"] for x in rows):
        rule = "Cash from operations against net profit, added up. Passes at ₹1 or more."
        if earned > 0:
            out.append(_ask("Cash", "Does profit turn into cash?", round(cfo / earned, 2) >= 1, f"₹{cfo / earned:.2f} came in for every ₹1 of profit {spell}".replace("₹-", "−₹") if cfo > 0 else f"Operations used up {_crore(-cfo)} {spell}", rule))
        else:
            out.append(_ask("Cash", "Does profit turn into cash?", cfo > 0, f"It made no profit {spell}, " + (f"yet operations brought in {_crore(cfo)}" if cfo > 0 else f"and operations used up {_crore(-cfo)}"), rule))
        out.append(_ask("Cash", "Does the business pay for its own growth?", cfo >= capex, (f"Operations brought in {_crore(cfo)}" if cfo >= 0 else f"Operations used up {_crore(-cfo)}") + f"; new plants and equipment took {_crore(capex)}", f"Cash from operations against spending on plant, {spell}. Passes when it covers all of it."))
    rule = "Operating profit against interest. Passes at three times or more."
    if L["interest"] <= 0:
        out.append(_ask("Debt", "Can it pay its interest with ease?", True, f"It paid none in {fy}", rule))
    else:
        x = L["ebit"] / L["interest"]
        out.append(_ask("Debt", "Can it pay its interest with ease?", round(x, 1) >= 3, f"Operating profit covers it {x:,.0f} times" if x >= 20 else f"Operating profit covers it {x:.1f} times" if x > 0 else f"It made no operating profit in {fy}", rule))
    net, rule = L["debt"] - L["liquid"], "Borrowings, leases and other long-term dues, less cash and investments, against a year of operating profit (EBITDA). Passes at three years or less."
    if net <= 0:
        out.append(_ask("Debt", "Could it clear its debt in a few years?", True, "It holds more cash and investments than it owes" if L["debt"] >= 0.5 else "It has no debt", rule))
    elif L["ebitda"] <= 0:
        out.append(_ask("Debt", "Could it clear its debt in a few years?", False, f"It owes {_crore(net)} more than it holds, and made no operating profit", rule))
    else:
        y = net / L["ebitda"]
        out.append(_ask("Debt", "Could it clear its debt in a few years?", round(y, 1) <= 3, f"In about {y:.1f} years of operating profit" if y >= 0.1 else "In a few weeks of operating profit", rule))
    if L["due_in"] and L["due_out"]:
        x = L["due_in"] / L["due_out"]
        out.append(_ask("Debt", "Can it meet the next year’s bills?", round(x, 2) >= 1, f"₹{x:.2f} of cash, stock and dues for every ₹1 it must pay within a year", "Current assets against current liabilities. Passes at ₹1 or more. Shops that are paid before they pay can live below it."))
    return out


def _lender_health(kind: str, rows: Sequence[Dict], cost: Optional[float]) -> List[Dict]:
    L, out = rows[-1], []
    fy = _fy(L["y"])
    ret = [_roe(rows, k) for k in range(1, len(rows))]
    if cost is not None and ret and ret[-1] is not None:
        out.append(_ask("Profit", "Does it earn more than its owners ask for?", _beats(ret[-1], cost), f"It earned {_pc(ret[-1])} on net worth. They ask for {_pc(cost)}", "Net profit as a share of average net worth. Passes when it beats the model’s cost of equity."))
    v = _versus(ret)
    if v:
        out.append(_ask("Profit", "Is that return better than it used to be?", _beats(*v), f"{_pc(v[0])} in {fy}, against {_pc(v[1])} on average before", "Passes when the last year beats the average of the years before."))
    if kind == "general":
        x = (L["claims"] + L["running"]) / L["earned"] if L["earned"] > 0 else None
        if x is not None:
            out.append(_ask("Costs", "Do premiums cover claims and costs?", round(x, 2) <= 1, f"It spent ₹{x * 100:.0f} for every ₹100 of premium earned", "Claims, commission and running costs against premium earned. Passes at ₹100 or less."))
    else:
        v = _versus([x["running"] / (x["income"] - x["interest"]) if x["income"] - x["interest"] > 0 else None for x in rows])
        if v:
            out.append(_ask("Costs", "Do running costs eat less of its income than before?", _beats(v[1], v[0]), f"{_pc(v[0])} of income in {fy}, against {_pc(v[1])} on average before", "Running costs as a share of income after interest paid. Passes when the last year is below the average of the years before."))
        v = _versus([x["provisions"] / x["loans"] if x["loans"] > 0 else None for x in rows])
        if v and L["provisions"] > -0.02 * L["loans"]:
            out.append(_ask("Loans", "Is it setting aside less for bad loans?", _beats(v[1], v[0], 4), f"{_pc(v[0], 2)} of loans in {fy}, against {_pc(v[1], 2)} on average before", "The year’s provisions as a share of loans. Passes when the last year is below the average of the years before."))
        if L["bad"] is not None and L["loans"] > 0 and 0 < L["bad"] < L["loans"]:
            x = L["bad"] / L["loans"]
            out.append(_ask("Loans", "Are few of its loans bad?", round(x, 4) <= 0.01, f"{_pc(x, 2)} of loans are bad, after what is already set aside", "Net bad loans as a share of loans. Passes at 1% or less."))
    v = _versus([x["equity"] / x["assets"] if x["assets"] > 0 else None for x in rows])
    if v and kind != "general":        # an insurer's form nets its assets against policyholders' funds
        out.append(_ask("Safety", "Is its cushion as thick as before?", _beats(*v), f"{_pc(v[0])} of all it holds belongs to its owners, against {_pc(v[1])} on average before", "Net worth as a share of everything it holds. Passes when the last year is no thinner than the average of the years before."))
    return out


# ---------------------------------------------------------------- one, three and five years out
def outlook(years: Sequence[int], n_hist: int, rows: Sequence[Tuple[str, Sequence[Optional[float]]]]) -> Optional[Dict]:
    """`rows` are (label, values over all years). Forecast growth runs from the last reported year."""
    last, ahead = n_hist - 1, [k for k in (1, 3, 5) if n_hist - 1 + k < len(years)]
    if last < 0 or not ahead:
        return None
    out = []
    for lab, v in rows:
        base = v[last]
        out.append({"label": lab, "vals": [_r(x, 4) for x in v],
                    "steps": [{"n": k, "year": years[last + k], "v": _r(v[last + k], 4), "change": _r(v[last + k] / base - 1) if base and base > 0 and v[last + k] is not None else None} for k in ahead],
                    "ahead": _r(growth(base, v[last + ahead[-1]], ahead[-1])),
                    "past": [{"n": n, "g": _r(growth(v[last - n], base, n))} for n in sorted({1, 3, last}) if 1 <= n <= last and growth(v[last - n], base, n) is not None]})
    return {"years": list(years), "n_hist": n_hist, "rows": out}


# ---------------------------------------------------------------- sold in ten years
def sale(year: int, profit: float, held: float, each: float, value: float, price: float, now: Optional[float], kind: str) -> Optional[Dict]:
    """The value of a share is `held + each * N`: the cash until that year, plus N times that year's profit, both in today's money.

    The model never sells. Running it to the same year and reading off what the rest is worth gives the multiple it amounts to.
    """
    if profit <= 0 or each <= 0:
        return None
    own, need = (value - held) / each, (price - held) / each
    return {"year": year, "profit": _r(profit, 2), "held": _r(held, 6), "each": _r(each, 8), "own": _r(own, 4), "need": _r(need, 4) if need > 0 else None, "now": _r(now, 2) if now and 0 < now < 500 else None, "kind": kind}


def sale_firm(res, vi, last_year: int, last_nopat: float) -> Optional[Dict]:
    """From a DCF: free cash flow for up to ten years, then N times profit after tax and before interest."""
    st = res.stage2
    extra = min(5, len(st["nopat"])) if st else 0
    n, shift, w = len(res.fcff) + extra, 0.5 if res.mid_year else 0.0, res.wacc
    profit = st["nopat"][extra - 1] if extra else res.build["nopat"][-1]
    flows = sum(res.pv_fcff) + (sum(st["pv"][:extra]) if extra else 0.0)
    rest = res.equity_value - res.enterprise_value                 # cash and associates less debt and minorities
    roll = (1 + res.ke) ** vi.roll_forward_years / vi.shares
    held = (flows + rest) * roll - vi.dividends_since_valuation_date
    each = profit / (1 + w) ** n * roll
    now = (res.price * vi.shares - rest) / last_nopat if last_nopat > 0 else None
    return sale(last_year + n, profit, held, each, res.value_per_share, res.price, now, "firm")


def sale_equity(year: int, pays: Sequence[float], profit: float, ke: float, equity_value_share: float, shares: float, roll_years: float, paid: float, other: float, price: float, last_profit: float) -> Optional[Dict]:
    """From net worth: the dividends until then, and N times that year's net profit. `other` is value a share outside the model."""
    n, roll = len(pays), (1 + ke) ** roll_years / shares
    held = sum(d / (1 + ke) ** (t + 1) for t, d in enumerate(pays)) * roll - paid + other
    each = profit / (1 + ke) ** n * roll
    return sale(year, profit, held, each, equity_value_share, price, (price - other) * shares / last_profit if last_profit > 0 else None, "equity")


def need_line(s: Optional[Dict]) -> Optional[Dict]:
    """The same thing as one more way to say what the price needs."""
    if not s or not s["need"] or not 0 < s["need"] <= 200:
        return None
    return {"v": round(s["need"], 1), "f": "x0", "what": f"yearly profit, paid for the whole business in {_fy(s['year'])}", "against": f"The model comes to {s['own']:.0f} times" if s["own"] > 0 else "The model leaves nothing to sell by then"}


def glance(kind: str, rows: Sequence[Dict], early: Sequence[Tuple[int, float, float]] = (), cost: Optional[float] = None, mix: Optional[Sequence[Tuple[str, float]]] = None, basis: Optional[Basis] = None) -> Optional[Dict]:
    if not rows:
        return None
    since = basis.since if basis else None
    good = [(a, v) for a, v in (mix or []) if v and v > 0]
    tot = sum(v for _, v in good)
    top = sorted(good, key=lambda x: -x[1])
    if len(top) > 6:
        top = top[:5] + [(f"{len(top) - 5} smaller ones", sum(v for _, v in top[5:]))]
    return {"minute": minute(kind, rows, early, basis), "hundred": hundred(kind, rows, since), "health": health(kind, rows, early, cost, since),
            "mix": [{"label": a, "share": _r(v / tot, 4)} for a, v in top] if len(good) > 1 else [], "mix_year": rows[-1]["y"]}
