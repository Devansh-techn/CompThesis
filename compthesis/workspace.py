"""Every model for one company, in one payload, for the web app.

`company_workspace(dir)` returns the full chain (filings, ratios, revenue build, statements, cost of capital, valuation,
cases, peers, checks). With a `Case` (edited drivers, inputs or quick levers) the whole chain is re-run by the same
engine functions the Excel workbook and the PDF report use. Nothing here calculates finance of its own: it arranges.

Tables are {"title", "cols", "fc" (index of first forecast column), "rows": [{"label", "vals", "f", "s"}]}.
Formats: n0 n1 n2 numbers, p0 p1 p2 percentages, x1 x2 multiples, d0 days, r0 r2 rupees, y0 years.
Styles: total, memo, check.
"""
from __future__ import annotations

import copy
import csv
import dataclasses
import datetime as dt
import json
import math
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from . import analytics as an, glance as gl
from .commentary import flags as find_flags, summary as flag_summary, to_dict as flags_to_dict
from .comps import implied_values, load_peers, medians, peer_rows, ranges, subject_row
from .excel import DRIVER_META, MODEL_LAYOUT
from .forecast import forecast
from .ratios import hist_driver_series, ratios
from .reported import TIEOUT_TOL, tieout_values
from .schema import Drivers, load_project, validate
from .valuation import DEFAULT_SCENARIOS, Scenario, apply_scenario, run_dcf, run_scenarios

N_FMT = {"revenue_growth": "p1", "receivable_days": "d0", "inventory_days": "d0", "payable_days": "d0", "net_borrowing": "n0"}


@dataclass
class Case:
    """What the reader changed. Empty means the published model."""
    levers: Dict[str, float] = field(default_factory=dict)
    drivers: Dict[str, List[float]] = field(default_factory=dict)
    inputs: Dict[str, float] = field(default_factory=dict)

    @property
    def empty(self) -> bool:
        return not (self.levers or self.drivers or self.inputs)


class CaseError(ValueError):
    pass


# ---------------------------------------------------------------- small helpers
def _r(x, d=6):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(float(x), d)


def _row(label, vals, f="n0", s=None, **kw):
    out = {"label": label, "vals": [_r(v) for v in vals], "f": f}
    if s:
        out["s"] = s
    out.update(kw)
    return out


def _fy(y):
    return f"FY{y % 100}"


def _grp(x: float) -> str:
    """Indian digit grouping: 12,34,567. US companies get 1,234,567."""
    from .money import us
    s = f"{abs(x):.0f}"
    if us():
        return ("−" if x < 0 else "") + f"{abs(x):,.0f}"
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        s = re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head) + "," + tail
    return ("−" if x < 0 else "") + s


def _inr(x: float) -> str:
    """Rupees a share: whole ones from ₹100 up, with paise below that."""
    return "₹" + _grp(x) if abs(x) >= 100 or x == 0 else f"₹{x:.2f}".replace("₹-", "−₹")


def _cycle(days: Optional[float]) -> str:
    if days is None:
        return "no stock or dues to time"
    if abs(days) > 730:
        return "with no ordinary cycle of stock and dues"
    return f"cash back in {days:.0f} days" if days >= 0 else f"paid {-days:.0f} days before its own bills fall due"


def _pct(x, d=1):
    return f"{x * 100:.{d}f}%".replace("-", "−")


def _check(group, label, ok, detail="", warn=False):
    return {"group": group, "label": label, "ok": bool(ok), "level": "ok" if ok else ("warning" if warn else "error"), "detail": detail}


def _bound(name, v, lo, hi, f="p1"):
    if not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
        a, b = (f"{x * 100:g}%".replace("-", "−") if f[0] == "p" else f"{x:,.10g}".replace("-", "−") for x in (lo, hi))
        raise CaseError(f"{name} must be between {a} and {b}")
    return float(v)


def _five(name, vals, n, lo, hi, f="p1"):
    if len(vals) != n:
        raise CaseError(f"{name}: expected {n} yearly values")
    return [_bound(name, v, lo, hi, f) for v in vals]


LABELS = {
    "ppe": "Property, plant and equipment", "rou": "Right-of-use assets", "cwip": "Capital work in progress", "assoc": "Investments in associates",
    "nc_investments": "Investments, non-current", "nc_trade_rec": "Trade receivables, non-current", "nc_loans": "Loans, non-current",
    "nc_other_fin_assets": "Other financial assets, non-current", "dta": "Deferred tax assets", "other_nc_assets": "Other non-current assets",
    "cur_investments": "Investments, current", "cur_trade_rec": "Trade receivables", "cash_eq": "Cash and cash equivalents",
    "cur_loans": "Loans, current", "cur_other_fin_assets": "Other financial assets, current", "other_cur_assets": "Other current assets",
    "held_for_sale": "Assets held for sale", "nci": "Non-controlling interests", "nc_borrowings": "Borrowings, non-current",
    "nc_lease": "Lease liabilities, non-current", "nc_other_fin_liab": "Other financial liabilities, non-current", "nc_provisions": "Provisions, non-current",
    "dtl": "Deferred tax liabilities", "other_nc_liab": "Other non-current liabilities", "cur_borrowings": "Borrowings, current",
    "cur_lease": "Lease liabilities, current", "tp_mse": "Trade payables, micro and small enterprises", "tp_others": "Trade payables, others",
    "cur_other_fin_liab": "Other financial liabilities, current", "other_cur_liab": "Other current liabilities", "cur_provisions": "Provisions, current",
    "income_tax_liab": "Income tax liabilities", "total_equity_liab": "Total equity and liabilities", "cur_tax_assets": "Current tax assets",
    "rev_products": "Revenue from products", "rev_services": "Revenue from services", "rev_ops": "Revenue from operations",
    "materials": "Cost of materials", "purchases_stock_in_trade": "Purchases of stock-in-trade", "change_in_inventories": "Change in inventories",
    "reported_ebitda_incl_other_income": "EBITDA with other income, as reported", "depreciation_amortisation": "Depreciation and amortisation",
    "share_of_associates": "Share of associates' profit", "pat_owners": "Profit to owners", "pat_nci": "Profit to non-controlling interests",
    "cfo": "Cash flow from operations", "purchase_ppe_intangibles": "Purchase of PPE and intangibles", "sale_ppe": "Sale of PPE",
    "payment_rou_assets": "Payment for right-of-use assets", "cfi_total": "Cash flow from investing", "cff_total": "Cash flow from financing",
    "lt_borrowing_proceeds": "Long-term borrowings raised", "lt_borrowing_repayment": "Long-term borrowings repaid", "st_borrowing_net": "Short-term borrowings, net",
    "lt_borrowing_net": "Long-term borrowings, net", "net_change_in_cash": "Net change in cash", "fx_effect_on_cash": "Exchange effect on cash",
    "lease_net_additions_noncash": "Net lease additions, non-cash", "acceptances_net": "Acceptances, net", "cash_cf_end": "Closing cash, cash flow basis",
    "term_deposits_gt12m_noncurrent": "Term deposits over 12 months, non-current", "term_deposits_gt12m_current": "Term deposits over 12 months, current",
    "other_cash_equiv_investments": "Other investments counted as cash", "overdraft_in_borrowings": "Overdraft inside borrowings",
    "acceptances_included_in_trade_payables": "Acceptances inside trade payables", "esop_outstanding": "Employee stock options outstanding",
    "cash_rbi": "Cash and balances with the RBI", "bank_balances": "Balances with banks", "total": "Total", "provision_npa": "Provision for bad loans",
    "provision_npi": "Provision for bad investments", "provision_standard": "Provision for standard assets", "tax_current": "Current tax",
    "tax_deferred": "Deferred tax", "ofs_gain_hdbfs": "Gain on sale of HDB Financial shares", "provisions_and_contingencies": "Provisions and contingencies, with tax",
    "capital": "Share capital", "reserves": "Reserves and surplus", "advances": "Loans (advances)",
}
SECTIONS = {"balance_sheet": "Balance sheet", "profit_and_loss": "Profit and loss", "cash_flow": "Cash flow", "cash_note": "Note: cash and equivalents",
            "other_fin_assets_note": "Note: term deposits", "trade_payables_note": "Note: trade payables", "bank_balances_note": "Note: restricted bank balances",
            "notes": "Notes used"}
TOTAL_KEYS = {"total_assets", "total_equity", "total_equity_liab", "profit_before_tax", "profit_after_tax", "cfo", "cfi_total", "cff_total",
              "net_change_in_cash", "total", "net_profit", "reported_ebitda_incl_other_income"}


def _label(k: str) -> str:
    return LABELS.get(k) or k.replace("_", " ").capitalize()


def _split_url(text: str):
    m = re.search(r"https?://\S+", text or "")
    return ((text or "").replace(m.group(0), "").strip(" ;.,") if m else (text or ""), m.group(0) if m else None)


ORDER = ["balance_sheet", "profit_and_loss", "cash_flow"]


def _reported_tables(years, data, sources, feeds) -> List[Dict]:
    secs = sorted({s for y in years for s in data[y]}, key=lambda s: (ORDER.index(s) if s in ORDER else 9, s))
    out = []
    for s in secs:
        keys = []
        for y in years:
            keys += [k for k in data[y].get(s, {}) if k not in keys]
        rows = [_row(_label(k), [data[y].get(s, {}).get(k) for y in years], "n2", "total" if k in TOTAL_KEYS else None,
                     feeds=feeds.get(f"{s}.{k}")) for k in keys]
        src = []
        for y in years:
            t, u = _split_url(sources(y, s))
            src.append({"year": y, "text": t, "url": u})
        out.append({"title": SECTIONS.get(s, _label(s)), "cols": [_fy(y) for y in years], "fc": None, "rows": rows, "sources": src})
    return out


def market(base: str) -> Dict:
    mk, out = os.path.join(base, "market"), {}
    if os.path.exists(os.path.join(mk, "market_meta.json")):
        out["meta"] = json.load(open(os.path.join(mk, "market_meta.json"), encoding="utf-8"))
    pf = os.path.join(mk, "prices_daily.csv")
    if os.path.exists(pf):
        rows = list(csv.DictReader(open(pf, encoding="utf-8")))
        col = "close" if "close" in rows[0] else [k for k in rows[0] if k not in ("date", "nifty50_close")][0]
        start = dt.date.fromisoformat(rows[-1]["date"]) - dt.timedelta(days=365)
        out["prices"] = [{"date": r["date"], "close": float(r[col]), "index": float(r["nifty50_close"]) if r.get("nifty50_close") else None}
                         for r in rows if dt.date.fromisoformat(r["date"]) >= start]
    return out


def content(base: str, bank: bool) -> Dict:
    """Report narrative with its {{placeholders}} filled from the model run."""
    if not os.path.exists(os.path.join(base, "report_content.json")):
        return {}
    if bank:
        from .bank_report import BankReportData as Data
    else:
        from .report import ReportData as Data
    d = Data(os.path.join(base, "project.json"))
    c, fill = d.content, d.fill
    return {"headline": fill(c.get("headline", "")), "subtitle": c.get("subtitle"), "sector": c.get("sector"), "short_name": c.get("short_name"),
            "thesis": [{"title": t["title"], "text": fill(t["text"])} for t in c.get("thesis", [])],
            "risks_upside": [fill(x) for x in c.get("risks_upside", [])], "risks_downside": [fill(x) for x in c.get("risks_downside", [])],
            "monitorables": [fill(x) for x in c.get("monitorables", [])]}


def _lever(key, target, label, value, model, lo, hi, step, show, help_):
    return {"key": key, "target": target, "label": label, "value": _r(value), "model": _r(model), "min": lo, "max": hi, "step": step, "show": show, "help": help_}


# ================================================================ industrial companies
DRIVER_GROUPS = [("Costs and tax", ["cogs_pct", "sga_pct", "dep_rate", "tax_rate"]),
                 ("Working capital", ["receivable_days", "inventory_days", "payable_days", "other_ca_pct", "other_cl_pct"]),
                 ("Investment and funding", ["capex_pct", "net_borrowing", "interest_rate", "cash_yield", "payout", "associates_payout"])]
DRIVER_LABEL = {"cogs_pct": "Cost of goods, share of revenue", "sga_pct": "Selling and other costs, share of revenue", "dep_rate": "Depreciation, share of opening net assets",
                "tax_rate": "Tax rate", "receivable_days": "Days customers take to pay", "inventory_days": "Days of stock held", "payable_days": "Days taken to pay suppliers",
                "other_ca_pct": "Other current assets, share of revenue", "other_cl_pct": "Other current liabilities, share of revenue", "capex_pct": "Capital spending, share of revenue",
                "net_borrowing": "New borrowing, ₹ crore", "interest_rate": "Interest on opening debt", "cash_yield": "Return on opening cash", "payout": "Dividend payout",
                "associates_payout": "Associates' profit received as dividends", "revenue_growth": "Revenue growth"}
STEP = {"p1": 0.005, "p2": 0.0005, "d0": 1, "n0": 100, "x2": 0.01, "n2": 0.01, "r2": 1, "y0": 1, "x1": 0.5}
INPUTS = [("risk_free_rate", "Riskless rate", "p2", 0.0, 0.15), ("beta", "Beta", "n2", 0.1, 3.0), ("equity_risk_premium", "Equity risk premium", "p2", 0.0, 0.2),
          ("pre_tax_cost_of_debt", "Cost of debt before tax", "p2", 0.0, 0.25), ("terminal_growth", "Growth for ever", "p2", 0.0, 0.12),
          ("ronic", "Return on new investment, for ever", "p1", 0.05, 1.0), ("fade_years", "Years to fade", "y0", 0, 15),
          ("exit_multiple", "Exit multiple, cross-check only", "x1", 1, 100), ("price", "Share price", "r2", 1, 1e6)]
TOTALS = {"revenue", "ebitda", "ebit", "pbt", "net_income", "total_assets", "total_liabilities", "total_liab_equity", "cfo", "net_cash_flow"}
STATEMENT_LABEL = {"cogs": "Cost of goods sold, before depreciation", "sga": "Selling and other costs, before depreciation", "depreciation": "Depreciation and amortisation",
                   "interest_expense": "Interest, with leases", "exceptional_items": "Exceptional items, charge", "nci_share_of_profit": "of which to minority interests",
                   "net_income_owners": "Net income to owners", "cash": "Cash and equivalents", "investments": "Treasury investments and deposits",
                   "net_ppe": "Net property, plant and equipment", "equity": "Total equity, with minority interest", "minority_interest": "of which minority interest",
                   "total_liab_equity": "Total liabilities and equity", "balance_check": "Difference: assets less liabilities and equity", "capex": "Capital spending, outflow",
                   "associate_dividends": "of which dividends from associates", "dividends_paid": "Dividends paid, outflow", "net_borrowings": "Net borrowing",
                   "cash_recon": "Difference: change in cash less net cash flow"}
LIMITS = ["The revenue build covers sales only; margins are set for the whole company.", "Peers are compared on last year's results, not on forecasts.",
          "Interest is charged on opening balances, which avoids a circular model but lags a year of heavy borrowing.",
          "Short-term debt and leases stay flat, and tax is an effective rate rather than a cash-tax schedule.", "Minority interest is taken at book value."]


def _apply_fcff(p, case: Case):
    n = len(p.drivers["cogs_pct"])
    vals = {k: list(v) for k, v in p.drivers.values.items()}
    seg = copy.deepcopy(p.segments) if p.segments else None
    for key, v in case.drivers.items():
        if key.startswith("seg|"):
            parts = key.split("|")
            if not seg or len(parts) != 3:
                raise CaseError(f"Unknown assumption {key}")
            if parts[1] == "other":
                seg.other_operating_pct = _five("Other operating revenue", v, n, 0.0, 0.5)
                continue
            i = int(parts[1]) if parts[1].isdigit() else -1
            if not 0 <= i < len(seg.names) or parts[2] not in seg.inputs[seg.names[i]]:
                raise CaseError(f"Unknown assumption {key}")
            seg.inputs[seg.names[i]][parts[2]] = _five(seg.names[i], v, n, -0.5, 1.0)
        elif key in vals and not (key == "revenue_growth" and seg):
            f = N_FMT.get(key, "p1")
            lo, hi = (0, 730) if f == "d0" else (-1e6, 1e6) if key == "net_borrowing" else (-0.5, 1.0) if key == "revenue_growth" else (0.0, 1.5)
            own = p.drivers[key]                     # a builder's stock can last five years: the model's own figure is always allowed
            vals[key] = _five(DRIVER_LABEL.get(key, key), v, n, min(lo, 2 * min(own)), max(hi, 2 * max(own)), f)
        else:
            raise CaseError(f"Unknown assumption {key}")
    if seg:
        vals["revenue_growth"] = seg.forecast(p.hist.r["revenue"][-1])["revenue_growth"]
    spec = {k: (lab, lo, hi, f) for k, lab, f, lo, hi in INPUTS}
    ch = {}
    for k, v in case.inputs.items():
        if k not in spec:
            raise CaseError(f"Unknown input {k}")
        ch[k] = _bound(spec[k][0], v, *spec[k][1:])
    if "fade_years" in ch:
        ch["fade_years"] = int(round(ch["fade_years"]))
    lv = {}
    for k, v in case.levers.items():
        if k not in ("growth_delta", "cogs_delta", "wacc_delta"):
            raise CaseError(f"Unknown lever {k}")
        lv[k] = _bound(k, v, -0.2, 0.2)
    drivers = apply_scenario(Drivers(vals), Scenario("case", lv.get("growth_delta", 0.0), lv.get("cogs_delta", 0.0), 0.0, 0.0, 1.0))
    return drivers, dataclasses.replace(p.valuation, **ch), seg, lv


def fcff_workspace(base: str, case: Optional[Case] = None, static: bool = True, project=None) -> Dict:
    case = case or Case()
    p = project or load_project(os.path.join(base, "project.json"))
    drivers, vi, seg, lv = _apply_fcff(p, case)
    wd = lv.get("wacc_delta", 0.0)
    fin = forecast(p.hist, drivers)
    try:
        res = run_dcf(fin, vi, wd, 0.0)
        scen_in = p.scenarios or DEFAULT_SCENARIOS
        scen, weighted = run_scenarios(p.hist, drivers, vi, [dataclasses.replace(s, wacc_delta=s.wacc_delta + wd) for s in scen_in])
    except ValueError as e:
        raise CaseError(str(e))
    pub = p.valuation
    r, H, years = fin.r, fin.n_hist, fin.years
    cols, last = [_fy(y) for y in years], _fy(years[-1])
    fy = cols[H:]
    rat, hd = ratios(fin), hist_driver_series(fin)
    recon = [None] + [r["cash"][i] - r["cash"][i - 1] - r["net_cash_flow"][i] for i in range(1, fin.n)]

    # statements
    statements, cur = [], None
    for key, lab in MODEL_LAYOUT:
        if key == "h":
            cur = {"title": lab, "cols": cols, "fc": H, "rows": []}
            statements.append(cur)
            continue
        v = recon if key == "cash_recon" else r[key]
        s = "check" if key in ("balance_check", "cash_recon") else "memo" if lab.startswith("  ") else "total" if key in TOTALS else None
        cur["rows"].append(_row(STATEMENT_LABEL.get(key, lab.strip()), v, "n2" if s == "check" else "n0", s))
    statements[-1]["title"] = "Working totals"

    # forecast drivers
    groups = []
    if seg:
        rows = []
        for i, nm in enumerate(seg.names):
            h = seg.history[nm]
            hist_g = [(h[y] / h[y - 1] - 1) if y in h and y - 1 in h else None for y in years[:H]]
            for k in seg.inputs[nm]:
                what = {"volume": "volume", "price_mix": "price and mix", "growth": "growth"}[k]
                rows.append({"key": f"seg|{i}|{k}", "label": f"{nm}: {what}", "f": "p1", "step": 0.005, "hist": [_r(x) for x in hist_g] if k == "growth" else [None] * H,
                             "vals": [_r(x) for x in seg.inputs[nm][k]], "model": [_r(x) for x in p.segments.inputs[nm][k]], "note": (seg.notes or {}).get(nm, "")})
        rows.append({"key": "seg|other|pct", "label": "Other operating revenue, on top", "f": "p2", "step": 0.0005, "hist": [None] * H,
                     "vals": [_r(x) for x in seg.other_operating_pct], "model": [_r(x) for x in p.segments.other_operating_pct], "note": "Scrap sales, incentives and similar, held at last year's share of segment sales."})
        rows.append({"key": "revenue_growth", "label": "Revenue growth that follows", "f": "p1", "locked": True, "hist": [_r(x) for x in hd["revenue_growth"][:H]],
                     "vals": [_r(x) for x in drivers["revenue_growth"]], "model": [_r(x) for x in p.drivers["revenue_growth"]], "note": p.notes.get("revenue_growth", "")})
        groups.append({"title": "Revenue, business by business", "rows": rows})
        sf = seg.forecast(p.hist.r["revenue"][-1])
        hy = sorted({y for h in seg.history.values() for y in h})
        seg_table = {"title": "Sales by business", "cols": [_fy(y) for y in hy] + fy, "fc": len(hy),
                     "rows": [_row(nm, [seg.history[nm].get(y) for y in hy] + sf[nm]) for nm in seg.names]
                     + [_row("Net sales", [sum(seg.history[nm].get(y, 0) for nm in seg.names) for y in hy] + sf["net_sales"], "n0", "total"),
                        _row("Revenue from operations", [p.hist.r["revenue"][years.index(y)] for y in hy] + sf["revenue"], "n0", "total")]}
    else:
        groups.append({"title": "Revenue", "rows": [_drow(p, hd, drivers, "revenue_growth", H)]})
        seg_table = None
    for title, keys in DRIVER_GROUPS:
        groups.append({"title": title, "rows": [_drow(p, hd, drivers, k, H) for k in keys if k in drivers.values]})

    # ratios
    g = lambda title, items: {"title": title, "cols": cols, "fc": H, "rows": [_row(lab, rat[k], f) for k, lab, f in items]}
    ratio_tables = [
        g("Growth and margins", [("revenue_growth", "Revenue growth", "p1"), ("gross_margin", "Gross margin", "p1"), ("ebitda_margin", "EBITDA margin", "p1"),
                                 ("ebit_margin", "EBIT margin", "p1"), ("net_margin", "Net margin", "p1"), ("fcf_margin", "Free cash flow margin", "p1")]),
        g("Returns", [("roe", "Return on equity", "p1"), ("roce", "Return on capital employed", "p1"), ("roa", "Return on assets", "p1"), ("asset_turnover", "Asset turnover", "x2")]),
        g("Working capital", [("receivable_days", "Receivable days", "d0"), ("inventory_days", "Inventory days", "d0"), ("payable_days", "Payable days", "d0"),
                              ("cash_conversion_cycle", "Cash conversion cycle, days", "d0")]),
        g("Balance sheet strength", [("current_ratio", "Current ratio", "x2"), ("quick_ratio", "Quick ratio", "x2"), ("debt_to_equity", "Debt to equity", "x2"),
                                     ("net_debt_to_ebitda", "Net debt to EBITDA", "x2"), ("interest_coverage", "Interest cover", "x1")])]

    # valuation
    kd, tax_w = vi.pre_tax_cost_of_debt, vi.wacc_tax_rate if vi.wacc_tax_rate is not None else drivers["tax_rate"][-1]
    coc = [("Riskless rate", vi.risk_free_rate, "p2", None), ("Beta × equity risk premium", vi.beta * vi.equity_risk_premium, "p2", None), ("Cost of equity", res.ke, "p2", "total"),
           ("Cost of debt after tax", kd * (1 - tax_w), "p2", None), ("Weight of equity, at market value", res.weight_equity, "p1", None), ("Weight of debt", res.weight_debt, "p1", None)]
    if wd:
        coc.append(("Your adjustment", wd, "p2", None))
    coc.append(("Cost of capital (WACC)", res.wacc, "p2", "total"))
    b = res.build
    schedule = [{"title": "Five forecast years", "cols": fy, "fc": 0, "rows": [
        _row("EBIT", b["ebit"]), _row("Tax on EBIT", [-x for x in b["tax_on_ebit"]]), _row("Profit after tax, before financing (NOPAT)", b["nopat"], "n0", "total"),
        _row("Add back depreciation", b["depreciation"]), _row("Less capital spending", [-x for x in b["capex"]]), _row("Less rise in working capital", [-x for x in b["delta_nwc"]]),
        _row("Free cash flow to the firm", res.fcff, "n0", "total"), _row("Worth today", res.pv_fcff, "n0", "total")]}]
    flow_years, flows, pvs = list(years[H:]), list(res.fcff), list(res.pv_fcff)
    st2, L = res.stage2, vi.fade_years
    if st2:
        fyrs = [years[-1] + 1 + i for i in range(L)]
        schedule.append({"title": "Fade years", "cols": [_fy(y) for y in fyrs], "fc": 0, "rows": [
            _row("Growth", st2["growth"], "p1"), _row("Return on new investment", st2["ronic"], "p1"), _row("Share of profit reinvested", st2["reinvestment_rate"], "p1"),
            _row("NOPAT", st2["nopat"]), _row("Free cash flow to the firm", st2["fcff"], "n0", "total"), _row("Worth today", st2["pv"], "n0", "total")]})
        flow_years += fyrs
        flows += st2["fcff"]
        pvs += st2["pv"]
    nop_end = st2["nopat"][-1] if st2 else b["nopat"][-1]
    reinvest = res.terminal_growth / vi.ronic if vi.ronic else None
    terminal = [("NOPAT, one year after the last", nop_end * (1 + res.terminal_growth), "n0", None)]
    if reinvest is not None:
        terminal.append(("Share reinvested to keep growing", reinvest, "p1", None))
    terminal += [("Value at that point", res.terminal_value, "n0", None), ("Worth today", res.pv_terminal_value, "n0", "total")]
    bridge = [(f"Cash flows, {fy[0]} to {last}", res.sum_pv_fcff), ("Fade years", res.pv_stage2), ("Everything after", res.pv_terminal_value), ("Enterprise value", res.enterprise_value, True),
              ("Debt, with leases", -res.total_debt), ("Its lending arm’s borrowings, counted in its costs", res.lending_debt), ("Cash and treasury investments", res.cash + res.investments), ("Associates", res.investments_in_associates),
              ("Minority interest", -res.minority_interest), ("Other debt-like items", -res.other_debt_like), ("Equity value", res.equity_value, True)]
    inputs = [{"key": k, "label": lab, "f": f, "step": STEP[f] if f != "p2" else 0.0025, "val": _r(getattr(vi, k)), "model": _r(getattr(pub, k)),
               "note": p.notes.get(k, "")} for k, lab, f, *_ in INPUTS if getattr(pub, k) is not None]
    fixed = [("Shares, diluted, crore", vi.shares, "n2", p.notes.get("shares", "")), ("Equity value a share, 31 March", res.value_per_share_fye, "r2", ""),
             (f"Rolled forward {vi.roll_forward_years:.2f} years at the cost of equity", res.value_per_share_fye * (1 + res.ke) ** vi.roll_forward_years, "r2", p.notes.get("roll_forward", "")),
             ("Less dividends paid since", -vi.dividends_since_valuation_date, "r2", "")]

    # cases
    i_w, i_g, i_c = an.implied_wacc(fin, vi), an.implied_terminal_growth(fin, vi, wd), an.implied_growth_cagr(p.hist, drivers, vi, 10, wd)
    hist_cagr = (r["revenue"][H - 1] / r["revenue"][0]) ** (1 / (H - 1)) - 1 if H > 1 else None
    needs = [{"v": _r(v), "f": f, "what": w, "against": a} for v, f, w, a in (
        (i_w, "p1", "cost of capital", f"The model uses {_pct(res.wacc)}"), (i_g, "p1", "growth for ever", f"The model uses {_pct(res.terminal_growth)}"),
        (i_c, "p0", "revenue growth a year, for ten years", "Only one year is on file" if hist_cagr is None else f"{'The last year grew' if H == 2 else f'The last {H - 1} years averaged'} {_pct(hist_cagr, 0)}")) if v is not None]
    sold = gl.sale_firm(res, vi, years[H - 1], r["ebit"][H - 1] * (1 - drivers["tax_rate"][0]))
    if (extra := gl.need_line(sold)):
        needs.append(extra)
    op = an.operating_grid(p.hist, drivers, vi, wd)
    grids = [{"id": "wacc_g", "title": "Growth for ever and the cost of capital", "corner": "Growth for ever, by cost of capital", "cf": "p1", "rf": "p1",
              "cols": res.sensitivity_waccs, "rows": res.sensitivity_gs, "grid": res.sensitivity}]
    grids.append({"id": "ops", "title": "Revenue growth and cost of goods", "corner": "Change in cost of goods, by change in growth", "cf": "pp", "rf": "pp",
                  "cols": op["growth_deltas"], "rows": op["cogs_deltas"], "grid": op["grid"]})
    exit_ = None
    if vi.exit_multiple:
        ex = an.wacc_exit_grid(fin, vi, res)
        grids.append({"id": "exit", "title": "Selling the business at a multiple instead", "corner": "Multiple of EBITDA, by cost of capital", "cf": "p1", "rf": "x1",
                      "cols": ex["waccs"], "rows": ex["multiples"], "grid": ex["grid"],
                      "note": "A cross-check, not our value. It assumes someone pays today's high multiple again in the last forecast year, so it repeats the market's optimism."})
        exit_ = res.exit_cross_value_per_share
    for x in grids:
        x["cols"], x["rows"], x["grid"] = [_r(v) for v in x["cols"]], [_r(v) for v in x["rows"]], [[_r(v, 2) for v in row] for row in x["grid"]]
    scenarios = [{"name": o.scenario.name, "p": o.scenario.probability, "growth": s.growth_delta, "cogs": s.cogs_delta, "wacc": s.wacc_delta, "g": s.tg_delta,
                  "value": _r(o.dcf.value_per_share, 2), "upside": _r(o.dcf.upside)} for o, s in zip(scen, scen_in)]
    low, high = min(x["value"] for x in scenarios), max(x["value"] for x in scenarios)
    m = an.multiples(fin, res)
    mult = {"title": "What you pay, and what our value implies", "cols": ["At the price", "At our value"], "fc": None, "rows": [
        _row(f"EV to EBITDA, {cols[H - 1]}", [m["ev_ebitda_trailing"], m["dcf_ev_ebitda_trailing"]], "x1"), _row(f"EV to EBITDA, {cols[H]}", [m["ev_ebitda_forward"], m["dcf_ev_ebitda_forward"]], "x1"),
        _row(f"Price to earnings, {cols[H - 1]}", [m["pe_trailing"], m["pe_trailing"] and m["pe_trailing"] * res.value_per_share / res.price], "x1"),
        _row(f"Price to earnings, {cols[H]}", [m["pe_forward"], m["pe_forward"] and m["pe_forward"] * res.value_per_share / res.price], "x1")]}

    peers = _fcff_peers(p, fin, res) if p.peers_path else None

    # checks
    issues = validate(p.hist)
    ties = tieout_values(p.reported, p.hist) if p.reported else []
    checks = []
    for lab, a, c in ties:
        worst = max(abs(x - y) for x, y in zip(a, c))
        checks.append(_check("Against the filings", lab, worst <= TIEOUT_TOL, f"Largest difference in {H} years: ₹{worst:.2f} crore"))
    bal = max(abs(x) for x in r["balance_check"])
    checks += [
        _check("Inside the statements", "The balance sheet balances in every year", bal < 0.5, f"Largest gap in {fin.n} years: ₹{bal:.2f} crore. Cash comes from the cash flow statement, so this is a real test"),
        _check("Inside the statements", "Cash agrees with the cash flow statement", all(abs(x) < 0.5 for x in recon[1:]), f"Largest gap: ₹{max(abs(x) for x in recon[1:]):.2f} crore"),
        _check("Inside the statements", "Equity moves with profit and dividends", not any("equity roll" in i.message for i in issues), "; ".join(i.message for i in issues if "equity roll" in i.message) or "Within 3% every year", warn=True),
        _check("Inside the statements", "Cash never runs out", min(r["cash"][H:]) >= 0, f"Lowest forecast balance: ₹{_grp(min(r['cash'][H:]))} crore", warn=True),
        _check("Inside the statements", "Debt never goes negative", min(r["long_term_debt"][H:]) >= 0),
        _check("Inside the valuation", "Cost of capital is above growth for ever", res.wacc > res.terminal_growth, f"{_pct(res.wacc)} against {_pct(res.terminal_growth)}"),
        _check("Inside the valuation", "Growth for ever stays below the riskless rate", res.terminal_growth <= vi.risk_free_rate, f"{_pct(res.terminal_growth)} against {_pct(vi.risk_free_rate, 2)}", warn=True),
        _check("Inside the valuation", "New investment earns more than it costs", not vi.ronic or vi.ronic > res.wacc, f"{_pct(vi.ronic or 0)} against {_pct(res.wacc)}", warn=True),
        _check("Inside the valuation", "Cash flow is positive in every forecast year", min(res.fcff) >= 0, f"Lowest: ₹{_grp(min(res.fcff))} crore", warn=True),
        _check("Inside the valuation", "Final-year spending covers depreciation", r["capex"][-1] >= r["depreciation"][-1], f"₹{_grp(r['capex'][-1])} crore against ₹{_grp(r['depreciation'][-1])} crore", warn=True),
        _check("Inside the valuation", "Final-year growth is not below growth for ever", drivers["revenue_growth"][-1] >= res.terminal_growth, f"{_pct(drivers['revenue_growth'][-1])} against {_pct(res.terminal_growth)}", warn=True),
        _check("Inside the valuation", "At least a quarter of the value falls inside the five-year forecast", res.tv_share_of_ev <= 0.75, f"{_pct(res.tv_share_of_ev, 0)} lies beyond {last}, so long-run assumptions carry the value", warn=True),
        _check("Inside the valuation", "Bear is below base, and base below bull", low <= res.value_per_share <= high, f"{_inr(low)}, {_inr(res.value_per_share)}, {_inr(high)}", warn=True),
    ]
    npass = sum(c["ok"] for c in checks)
    n_fig = sum(1 for y in p.reported.data.values() for s in y.values() for v in s.values() if v is not None) if p.reported else 0

    ov = lambda n: rat[n][H - 1]
    chain = [
        ("filings", "Reported statements", "What did the company report?", f"{n_fig} figures from {H} years of annual reports; {sum(c['ok'] for c in checks if c['group'] == 'Against the filings')} of {len(ties)} totals agree", "Reported"),
        ("analysis", "Ratio analysis", "How good is the business?", f"{_pct(ov('ebitda_margin') or 0)} EBITDA margin, {_pct(ov('roce') or 0)} return on capital, {_cycle(ov('cash_conversion_cycle'))}", "Ratios"),
        ("forecast", "Revenue build and drivers", "Where will growth come from?", (f"{len(seg.names)} businesses, revenue" if seg else "Revenue") + f" up {_pct(drivers['revenue_growth'][0])} in {fy[0]} and {_pct(drivers['revenue_growth'][-1])} by {last}", "Segments, Assumptions"),
        ("statements", "Three-statement model", "What will it earn, own and owe?", f"{'Net income' if r['net_income'][-1] >= 0 else 'A loss'} of ₹{_grp(abs(r['net_income'][-1]))} crore in {last}; " + (f"balances in all {fin.n} years" if bal < 0.5 else "does not balance"), "Model"),
        ("valuation", "Cost of capital", "What return should investors ask for?", f"{_pct(res.wacc, 2)} a year, with equity at {_pct(res.ke, 2)}", "DCF"),
        ("valuation", "Three-stage cash flow (DCF)", "What is the cash worth today?", f"{_inr(res.value_per_share)} a share", "DCF"),
        ("cases", "Scenarios and sensitivity", "What if we are wrong?", f"{_inr(low)} in the bear case, {_inr(high)} in the bull case, {_inr(weighted)} weighted", "Scenarios, Sens"),
        ("cases", "Reverse valuation", "What would make today's price fair?", (f"{_pct(i_c, 0)} revenue growth a year for ten years" if i_c is not None else "Nothing in a sensible range"), "Scenarios"),
        ("peers", "Comparable companies", "What do rivals trade at?", (f"₹{_grp(min(x['mid'] for x in peers['implied']))} to ₹{_grp(max(x['mid'] for x in peers['implied']))} a share at rivals' multiples" if peers else "Not built for this company yet"), "Comps" if peers else None),
        ("checks", "Model checks", "Can the model be trusted?", f"{npass} of {len(checks)} passed" + (f", {len(checks) - npass} flagged" if npass < len(checks) else ""), "Checks")]

    out = {
        "id": os.path.basename(os.path.normpath(base)), "engine": "fcff", "name": p.company, "ticker": p.ticker, "method": "Three-stage DCF",
        "years": years, "n_hist": H,
        "result": {"value": _r(res.value_per_share, 2), "fye": _r(res.value_per_share_fye, 2), "price": res.price, "upside": _r(res.upside), "rating": res.rating,
                   "low": low, "high": high, "range_label": "Bear to bull case", "weighted": _r(weighted, 2), "exit": _r(exit_, 2)},
        "statements": statements, "drivers": groups, "segments": seg_table, "ratios": ratio_tables,
        "charts": [{"title": "Revenue", "kind": "bars", "vals": [_r(x) for x in r["revenue"]], "f": "n0"}, {"title": "EBITDA margin", "kind": "line", "vals": [_r(x) for x in rat["ebitda_margin"]], "f": "p1"},
                   {"title": "Return on capital employed", "kind": "line", "vals": [_r(x) for x in rat["roce"]], "f": "p1"},
                   {"title": "Free cash flow", "kind": "bars", "vals": [_r(r["cfo"][i] - r["capex"][i]) for i in range(fin.n)], "f": "n0"}],
        "sale": sold, "outlook": gl.outlook(years, H, [("Sales", r["revenue"]), ("Operating profit", r["ebitda"]), ("Net profit", r["net_income"])]),
        "coc": _lines(coc), "schedule": schedule, "terminal": _lines(terminal), "bridge": [{"label": x[0], "v": _r(x[1], 1), "total": len(x) > 2} for x in bridge],
        "flows": {"years": flow_years, "vals": [_r(x) for x in flows], "pv": [_r(x) for x in pvs], "n_solid": fin.n_forecast},
        "inputs": inputs, "fixed": _lines(fixed, note=True), "needs": needs, "grids": grids, "scenarios": scenarios, "multiples": mult, "peers": peers, "checks": checks,
        "chain": [dict(zip(("tab", "name", "q", "out", "sheet"), x)) for x in chain], "limits": LIMITS, "warnings": res.warnings,
        "levers": [
            _lever("growth_delta", "lever", "Revenue growth, each year", lv.get("growth_delta", 0), 0, -0.08, 0.08, 0.005, "pp", "Added to every forecast year"),
            _lever("cogs_delta", "lever", "Cost of goods, share of revenue", lv.get("cogs_delta", 0), 0, -0.04, 0.04, 0.0025, "pp2", "Lower means a fatter gross margin"),
            _lever("wacc_delta", "lever", "Cost of capital", wd, 0, -0.04, 0.04, 0.0025, "wacc", f"We use {_pct(res.wacc, 2)}" + (f"; the price needs {_pct(i_w)}" if i_w is not None else "")),
            _lever("terminal_growth", "input", "Growth for ever", vi.terminal_growth, pub.terminal_growth, 0.02, 0.08, 0.0025, "p2", f"The riskless rate is {_pct(vi.risk_free_rate, 2)}"),
            _lever("ronic", "input", "Return on new investment", vi.ronic or 0.2, pub.ronic or 0.2, 0.1, 0.8, 0.05, "p0", "Sets how much must be reinvested to keep growing"),
            _lever("fade_years", "input", "Years to fade", vi.fade_years, pub.fade_years, 0, 15, 1, "y0", "How long growth and returns take to settle")],
    }
    if static:
        feeds = {}
        for item, terms in (p.reported.mapping["items"] if p.reported else {}).items():
            lab = STATEMENT_LABEL.get(item) or dict(MODEL_LAYOUT).get(item, _label(item)).strip()
            for t in terms:
                feeds.setdefault(t[1], [])
                if lab not in feeds[t[1]]:
                    feeds[t[1]].append(lab)
        feeds = {k: ", ".join(v) for k, v in feeds.items()}
        fl = find_flags(fin)
        out.update({"reported": _reported_tables(p.reported.years, p.reported.data, lambda y, s: p.reported.sources[y].get(s) or p.reported.sources[y].get("all", ""), feeds) if p.reported else [],
                    "reported_basis": p.reported.basis if p.reported else "", "flags": {"items": flags_to_dict(fl), "text": flag_summary(fl, p.company)},
                    "segment_source": _split_url(seg.source)[0] if seg else None,
                    "glance": gl.glance("ordinary", gl.project_rows(p), cost=run_dcf(forecast(p.hist, p.drivers), pub).wacc,
                                        mix=[(nm, h.get(years[H - 1], 0.0)) for nm, h in seg.history.items()] if seg else None) if p.reported else None})
    return out


def _drow(p, hd, drivers, k, H):
    f = N_FMT.get(k, "p1")
    return {"key": k, "label": DRIVER_LABEL.get(k, DRIVER_META[k][0]), "f": f, "step": STEP[f], "hist": [_r(x) for x in hd[k][:H]], "vals": [_r(x) for x in drivers[k]],
            "model": [_r(x) for x in p.drivers[k]], "note": p.notes.get(k, "")}


def _lines(rows, note=False):
    if note:
        return [{"label": a, "v": _r(b), "f": c, "note": d} for a, b, c, d in rows]
    return [{"label": a, "v": _r(b), "f": c, "total": d == "total"} for a, b, c, d in rows]


def _fcff_peers(p, fin, res) -> Dict:
    raw = load_peers(p.peers_path)
    rows = peer_rows(raw)
    t = raw["statutory_tax_rate_for_normalisation"]
    sub = subject_row(p.company, fin, res, t)
    med, rng, imp = medians(rows), ranges(rows), implied_values(sub, medians(rows), res)
    adj = an.bridge_adjustment(res)
    at = {"ev_ebitda": lambda x: (x * sub.ebitda - adj) / res.shares, "pe": lambda x: x * sub.norm_pat / res.shares, "pb": lambda x: x * sub.equity_owners / res.shares}
    fs = ["n0", "x1", "x1", "x1", "p1", "p1", "n2"]
    line = lambda x: [x.market_cap, x.ev_ebitda, x.pe, x.pb, x.ebitda_margin, x.roe, x.beta_3y]
    out = [{"label": sub.name, "vals": [_r(v) for v in line(sub)[:-1]] + [_r(p.valuation.beta)], "s": "total"}]
    out += [{"label": x.name + ("" if x.include else " (shown, not counted)"), "vals": [_r(v) for v in line(x)]} for x in rows]
    out.append({"label": "Middle of the counted rivals", "vals": [None, _r(med["ev_ebitda"]), _r(med["pe"]), _r(med["pb"]), _r(med["ebitda_margin"]), _r(med["roe"]), None], "s": "memo"})
    names = {"ev_ebitda": "On EV to EBITDA", "pe": "On price to earnings", "pb": "On price to book"}
    keys = ["ev_ebitda", "pe"]     # book value is a poor yardstick for asset-light consumer businesses; shown in the table only
    notes = raw.get("method_notes")
    return {"cols": ["Market value, ₹ crore", "EV to EBITDA", "Price to earnings, before one-offs", "Price to book", "EBITDA margin", "Return on equity", "Beta"], "fs": fs, "rows": out,
            "implied": [{"label": names[k], "low": _r(at[k](rng[k][0]), 2), "mid": _r(imp[k], 2), "high": _r(at[k](rng[k][1]), 2)} for k in keys],
            "note": notes if isinstance(notes, str) else " ".join(notes or []), "sources": [{"name": x["name"], "url": x["source"], "note": x.get("notes", "")} for x in raw["peers"]]}


# ================================================================ banks
BANK_DRIVERS = {"advances_growth": ("Loan growth", "p1"), "deposits_growth": ("Deposit growth", "p1"), "nim": ("Net interest margin", "p2"),
                "other_income_to_assets": ("Other income, share of assets", "p2"), "cost_to_income": ("Cost to income", "p1"), "credit_cost": ("Credit cost, share of loans", "p2"),
                "tax_rate": ("Tax rate", "p1"), "payout": ("Dividend payout", "p1")}
BANK_GROUPS = [("Balance sheet growth", ["advances_growth", "deposits_growth"]), ("Income", ["nim", "other_income_to_assets"]), ("Costs, losses and tax", ["cost_to_income", "credit_cost", "tax_rate"]), ("Funding", ["payout"])]
BANK_INPUTS = [("risk_free_rate", "Riskless rate", "p2", 0.0, 0.15), ("beta", "Beta", "n2", 0.1, 3.0), ("equity_risk_premium", "Equity risk premium", "p2", 0.0, 0.2),
               ("terminal_growth", "Growth for ever", "p2", 0.0, 0.10), ("long_run_roe", "Return on equity, long run", "p1", 0.05, 0.40),
               ("holdco_discount", "Discount on listed subsidiaries", "p0", 0.0, 0.6), ("price", "Share price", "r2", 1, 1e6)]
BANK_LIMITS = ["The bank is modelled on its own accounts; subsidiaries are added at market or book value.", "Borrowings balance the sheet, so faster deposits mean less borrowing.",
               "Unlisted subsidiaries sit at book value, which is cautious.", "The cost of the investment in subsidiaries still earns the interest margin in the forecast, worth about ₹2 to ₹3 a share.",
               "History starts in FY24, the first full year after the merger."]


def bank_workspace(base: str, case: Optional[Case] = None, static: bool = True, loaded=None) -> Dict:
    from . import bank as bk
    from .bank_peers import load_peers as load_bank_peers, metrics
    case = case or Case()
    raw, h, d0, vi0 = loaded or bk.load_bank(os.path.join(base, "project.json"))
    d = {k: list(v) for k, v in d0.items()}
    n = len(d["nim"])
    for k, v in case.drivers.items():
        if k not in d:
            raise CaseError(f"Unknown assumption {k}")
        d[k] = _five(BANK_DRIVERS[k][0], v, n, -0.3 if "growth" in k else 0.0, 1.0)
    lv = {}
    for k, v in case.levers.items():
        if k not in ("ke_delta", "growth_delta", "nim_delta", "credit_cost_delta"):
            raise CaseError(f"Unknown lever {k}")
        lv[k] = _bound(k, v, -0.08, 0.08)
    for k, lever in (("advances_growth", "growth_delta"), ("deposits_growth", "growth_delta"), ("nim", "nim_delta"), ("credit_cost", "credit_cost_delta")):
        d[k] = [x + lv.get(lever, 0.0) for x in d[k]]
    spec = {k: (lab, lo, hi, f) for k, lab, f, lo, hi in BANK_INPUTS}
    ch = {}
    for k, v in case.inputs.items():
        if k not in spec:
            raise CaseError(f"Unknown input {k}")
        ch[k] = _bound(spec[k][0], v, *spec[k][1:])
    vi = dataclasses.replace(vi0, **ch)
    ked = lv.get("ke_delta", 0.0)
    if ked:      # the engine flexes the cost of equity directly; carry it through every derived figure
        vi_eff = dataclasses.replace(vi, risk_free_rate=vi.risk_free_rate + ked)
    else:
        vi_eff = vi
    try:
        res = bk.value_bank(h, d, vi, ke_delta=ked)
        sens = bk.sensitivity(h, d, vi_eff)
        i_roe, i_ke = bk.implied_long_run_roe(h, d, vi_eff), bk.implied_cost_of_equity(h, d, vi_eff)
    except (bk.BankDataError, ZeroDivisionError) as e:
        raise CaseError(str(e))
    der, f, B, P = h.derived(), res.rows, h.bs, h.pl
    H, years = len(h.years), h.years + res.years
    cols, fy = [_fy(y) for y in years], [_fy(y) for y in res.years]
    last = fy[-1]
    hist_other = [B["cash_rbi"][i] + B["bank_balances"][i] + B["investments"][i] for i in range(H)]
    hist_fixed = [B["fixed_assets"][i] + B["other_assets"][i] for i in range(H)]
    fc_other, fc_fixed = [a - b for a, b in zip(f["iea"], f["advances"])], [a - b for a, b in zip(f["total_assets"], f["iea"])]
    ta = B["total"] + f["total_assets"]
    dep, bor, ol, eq = B["deposits"] + f["deposits"], B["borrowings"] + f["borrowings"], B["other_liabilities"] + f["other_liabilities"], der["equity"] + f["equity"]
    chk = [ta[i] - dep[i] - bor[i] - ol[i] - eq[i] for i in range(len(years))]
    statements = [
        {"title": "Balance sheet", "cols": cols, "fc": H, "rows": [
            _row("Loans (advances)", B["advances"] + f["advances"]), _row("Cash, bank balances and investments", hist_other + fc_other), _row("Fixed and other assets", hist_fixed + fc_fixed),
            _row("Total assets", ta, "n0", "total"), _row("Deposits", dep), _row("Borrowings, the balancing item", bor), _row("Other liabilities", ol), _row("Equity", eq),
            _row("Total liabilities and equity", [a + b + c + e for a, b, c, e in zip(dep, bor, ol, eq)], "n0", "total"), _row("Difference: assets less liabilities and equity", chk, "n2", "check")]},
        {"title": "Profit and loss", "cols": cols, "fc": H, "rows": [
            _row("Net interest income", der["nii"] + f["nii"]), _row("Other income, core", der["core_other_income"] + f["other_income"]),
            _row("Operating expenses", der["opex"] + f["opex"]), _row("Credit provisions", der["credit_provisions"] + f["credit_provisions"]),
            _row("Profit before tax", der["pbt"] + f["pbt"], "n0", "total", note="Past years include one-off gains and dividends from subsidiaries, which core other income leaves out"),
            _row("Tax", der["tax"] + f["tax"]), _row("Net profit", der["pat"] + f["pat"], "n0", "total"), _row("Dividends", [None] * H + f["dividends"])]}]
    groups = [{"title": t, "rows": [{"key": k, "label": BANK_DRIVERS[k][0], "f": BANK_DRIVERS[k][1], "step": STEP[BANK_DRIVERS[k][1]], "hist": [_r(x) for x in der.get(k, [None] * H)],
                                     "vals": [_r(x) for x in d[k]], "model": [_r(x) for x in d0[k]], "note": raw.get("assumption_notes", {}).get(k, "")} for k in ks]} for t, ks in BANK_GROUPS]
    q = lambda title, items: {"title": title, "cols": cols, "fc": H, "rows": [_row(lab, list(a) + list(b), fm) for lab, a, b, fm in items]}
    ratio_tables = [
        q("Growth", [("Loan growth", der["advances_growth"], d["advances_growth"], "p1"), ("Deposit growth", der["deposits_growth"], d["deposits_growth"], "p1")]),
        q("Earnings quality", [("Net interest margin", der["nim"], f["nim"], "p2"), ("Other income, share of assets", der["other_income_to_assets"], d["other_income_to_assets"], "p2"),
                               ("Cost to income", der["cost_to_income"], d["cost_to_income"], "p1"), ("Credit cost, share of loans", der["credit_cost"], d["credit_cost"], "p2")]),
        q("Returns", [("Return on equity", der["roe"], f["roe"], "p1"), ("Return on assets", der["roa"], f["roa"], "p2")]),
        q("Funding and capital", [("Loans to deposits", der["cd_ratio"], f["cd_ratio"], "p1"), ("Borrowings, share of assets", der["borrowings_to_assets"], f["borrowings_to_assets"], "p1"),
                                  ("Equity, share of assets", der["equity_to_assets"], f["equity_to_assets"], "p1")])]
    ke, g = res.ke, vi.terminal_growth
    coc = [("Riskless rate", vi.risk_free_rate, "p2", None), ("Beta × equity risk premium", vi.beta * vi.equity_risk_premium, "p2", None)]
    if ked:
        coc.append(("Your adjustment", ked, "p2", None))
    coc.append(("Cost of equity", ke, "p2", "total"))
    bv, opens, pv = res.bv0, [], []
    for t in range(n):
        opens.append(bv)
        pv.append(f["residual_income"][t] / (1 + ke) ** (t + 1))
        bv = bv + f["pat"][t] - f["dividends"][t]
    schedule = [{"title": "Five forecast years", "cols": fy, "fc": 0, "rows": [
        _row("Net profit", f["pat"]), _row("Opening book value, without subsidiaries", opens), _row(f"Less what shareholders ask, {_pct(ke, 2)} of it", [-ke * x for x in opens]),
        _row("Residual income", f["residual_income"], "n0", "total"), _row("Worth today", pv, "n0", "total")]}]
    terminal = [(f"Book value at the end of {last}", bv, "n0", None), ("Fair price to book from then on", res.justified_pb_lr, "x2", None), ("Premium over book value", bv * (res.justified_pb_lr - 1), "n0", None), ("Worth today", res.pv_terminal_premium, "n0", "total")]
    bridge = [("Book value, March 2026, without subsidiaries", res.bv0), (f"Residual income, {fy[0]} to {last}", res.pv_ri), ("Everything after", res.pv_terminal_premium), ("The bank alone", res.bank_equity_value, True),
              ("Subsidiaries", res.subsidiaries_value), ("Equity value", res.equity_value, True)]
    vn = raw.get("valuation_notes", {})
    inputs = [{"key": k, "label": lab, "f": fm, "step": STEP.get(fm, 0.05) if fm != "p2" else 0.0025, "val": _r(getattr(vi, k)), "model": _r(getattr(vi0, k)), "note": vn.get(k, "")} for k, lab, fm, *_ in BANK_INPUTS]
    fixed = [("Shares, diluted, crore", vi.shares, "n2", vn.get("shares", "")), ("The bank alone, a share, 31 March", res.bank_equity_value / vi.shares, "r2", ""),
             (f"Rolled forward {vi.roll_forward_years:.2f} years at the cost of equity", res.bank_equity_value / vi.shares * (1 + ke) ** vi.roll_forward_years, "r2", vn.get("roll_forward", "")),
             ("Less dividends paid since", -vi.dividends_since_valuation_date, "r2", vn.get("dividends_since_valuation_date", "")), ("Plus subsidiaries, a share", res.subsidiaries_value / vi.shares, "r2", "")]
    needs = [{"v": _r(v), "f": fm, "what": w, "against": a} for v, fm, w, a in (
        (i_roe, "p1", "return on equity, long run", f"The model uses {_pct(vi.long_run_roe)}; {cols[H - 1]} was {_pct(der['roe'][-1])}"), (i_ke, "p1", "cost of equity", f"The model uses {_pct(ke)}")) if v is not None]
    sold = gl.sale_equity(res.years[-1], f["dividends"], f["pat"][-1], ke, res.value_per_share, vi.shares, vi.roll_forward_years, vi.dividends_since_valuation_date,
                          res.subsidiaries_value / vi.shares, res.price, der["pat"][-1])
    if (extra := gl.need_line(sold)):
        needs.append(extra)
    grid = {"id": "ke_roe", "title": "Long-run return and the cost of equity", "corner": "Return on equity, by cost of equity", "cf": "p1", "rf": "p1", "cols": [_r(x) for x in sens["ke"]],
            "rows": [_r(x) for x in sens["roe_lr"]], "grid": [[_r(x, 2) for x in row] for row in sens["grid"]]}
    low, high = grid["grid"][2][4], grid["grid"][2][0]
    subs = {"title": "Subsidiaries", "cols": ["Stake", "Whole company", "Bank's share", "Discount", "Value used"], "fs": ["p1", "n0", "n0", "p0", "n0"], "fc": None,
            "rows": [{"label": s["name"], "vals": [_r(s["stake"]), _r(s["value"]), _r(s["attributable"]), _r(s["discount"]), _r(s["after_discount"])], "note": s.get("basis", "")} for s in res.subsidiaries_detail]}
    pr = load_bank_peers(base)
    peers = None
    if pr:
        m = metrics(pr, vi.risk_free_rate + ked, vi.equity_risk_premium, g)
        line = lambda x: [_r(x["mcap"]), _r(x["pb"]), _r(x["pe"]), _r(x["roe"]), _r(x["gnpa"]), _r(x["beta"]), _r(x["ke_capm"]), _r(x["ke_implied"])]
        md = m["median"]
        peers = {"cols": ["Market value, ₹ crore", "Price to book", "Price to earnings", "Return on equity", "Bad loans", "Beta", "Cost of equity", "Implied by the price"], "fs": ["n0", "x2", "x1", "p1", "p2", "n2", "p1", "p1"],
                 "rows": [{"label": x["name"], "vals": line(x), **({"s": "total"} if x["ticker"] == pr["subject"] else {})} for x in m["rows"]]
                 + [{"label": "Middle of the other three", "vals": [None, _r(md["pb"]), _r(md["pe"]), _r(md["roe"]), None, _r(md["beta"]), _r(md["ke_capm"]), _r(md["ke_implied"])], "s": "memo"}],
                 "implied": [{"label": lab, **{k: _r(m["implied"][key][k], 2) for k in ("low", "mid", "high")}} for lab, key in (("On price to book", "pb"), ("On price to earnings", "pe"))],
                 "note": pr["basis"] + " Implied by the price: the cost of equity at which a bank earning today's return for ever is worth today's price to book.",
                 "sources": [{"name": x["name"], "url": None, "note": x["source"]} for x in pr["banks"]]}
    worst = max(abs(x) for x in chk)
    checks = [_check("Against the filings", "Assets and liabilities add up to the reported totals", True, f"All {H} years, within ₹0.05 crore; the model will not load otherwise"),
              _check("Against the filings", "Profit and loss adds up to reported net profit", True, f"All {H} years, within ₹0.05 crore; the model will not load otherwise"),
              _check("Inside the statements", "The balance sheet balances in every year", worst < 0.5, f"Largest gap in {len(years)} years: ₹{worst:.2f} crore"),
              _check("Inside the statements", "Borrowings never go negative", min(f["borrowings"]) >= 0, f"Lowest: ₹{_grp(min(f['borrowings']))} crore", warn=True),
              _check("Inside the statements", "Capital does not run down", f["equity_to_assets"][-1] >= 0.08, f"Equity is {_pct(f['equity_to_assets'][-1])} of assets in {last}", warn=True),
              _check("Inside the valuation", "Cost of equity is above growth for ever", ke > g, f"{_pct(ke)} against {_pct(g)}"),
              _check("Inside the valuation", "Growth for ever stays below the riskless rate", g <= vi.risk_free_rate, f"{_pct(g)} against {_pct(vi.risk_free_rate, 2)}", warn=True),
              _check("Inside the valuation", "Long-run return is in line with the forecast", abs(vi.long_run_roe - f["roe"][-1]) <= 0.02, f"{_pct(vi.long_run_roe)} against {_pct(f['roe'][-1])} in {last}", warn=True)]
    npass = sum(c["ok"] for c in checks)
    rep = json.load(open(os.path.join(base, raw["historical"]["reported"]), encoding="utf-8"))["years"]
    n_fig = sum(1 for y in rep.values() for s, kv in y.items() if isinstance(kv, dict) for v in kv.values() if v is not None)
    chain = [
        ("filings", "Reported statements", "What did the bank report?", f"{n_fig} figures from {H} years of annual reports; every total agrees", "Reported"),
        ("analysis", "Ratio analysis", "How good is the bank?", f"{_pct(der['nim'][-1], 2)} interest margin, {_pct(der['roe'][-1])} return on equity, {_pct(der['cd_ratio'][-1])} of deposits lent", "Model"),
        ("forecast", "Growth and margin drivers", "Where will growth come from?", f"Loans up {_pct(d['advances_growth'][0])} and deposits {_pct(d['deposits_growth'][0])} in {fy[0]}", "Assumptions"),
        ("statements", "Bank balance sheet and profit", "What will it earn, own and owe?", f"Net profit of ₹{_grp(f['pat'][-1])} crore in {last}, {_pct(f['roe'][-1])} on equity", "Model"),
        ("valuation", "Cost of equity", "What return should shareholders ask for?", f"{_pct(ke, 2)} a year", "Valuation"),
        ("valuation", "Residual income", "What is the bank worth beyond its book?", f"₹{_grp(res.value_per_share - res.subsidiaries_value / vi.shares)} a share for the bank alone", "Valuation"),
        ("valuation", "Sum of the parts", "What are its subsidiaries worth?", f"₹{_grp(res.subsidiaries_value / vi.shares)} a share, taking the total to {_inr(res.value_per_share)}", "Valuation"),
        ("cases", "Sensitivity and reverse valuation", "What would make today's price fair?", (f"A {_pct(i_roe)} long-run return on equity" if i_roe is not None else "Nothing in a sensible range"), "Sens"),
        ("peers", "Comparable banks", "What do rivals trade at?", (f"₹{_grp(min(x['mid'] for x in peers['implied']))} to ₹{_grp(max(x['mid'] for x in peers['implied']))} a share at rivals' multiples" if peers else "Not built for this company yet"), "Peers" if peers else None),
        ("checks", "Model checks", "Can the model be trusted?", f"{npass} of {len(checks)} passed" + (f", {len(checks) - npass} flagged" if npass < len(checks) else ""), "Checks")]
    out = {
        "id": os.path.basename(os.path.normpath(base)), "engine": "bank", "name": raw["company"]["name"], "ticker": raw["company"]["ticker"], "method": "Residual income", "years": years, "n_hist": H,
        "result": {"value": _r(res.value_per_share, 2), "fye": _r(res.value_per_share_fye, 2), "price": res.price, "upside": _r(res.upside), "rating": res.rating, "low": low, "high": high,
                   "range_label": "Cost of equity a point either way", "weighted": None, "exit": None},
        "statements": statements, "drivers": groups, "segments": None, "ratios": ratio_tables,
        "charts": [{"title": "Net profit", "kind": "bars", "vals": [_r(x) for x in der["pat"] + f["pat"]], "f": "n0"}, {"title": "Return on equity", "kind": "line", "vals": [_r(x) for x in der["roe"] + f["roe"]], "f": "p1"},
                   {"title": "Net interest margin", "kind": "line", "vals": [_r(x) for x in der["nim"] + f["nim"]], "f": "p2"}, {"title": "Loans to deposits", "kind": "line", "vals": [_r(x) for x in der["cd_ratio"] + f["cd_ratio"]], "f": "p1"}],
        "sale": sold, "outlook": gl.outlook(years, H, [("Loans", B["advances"] + f["advances"]), ("Net profit", der["pat"] + f["pat"]), ("Net worth", eq)]),
        "coc": _lines(coc), "schedule": schedule, "terminal": _lines(terminal), "bridge": [{"label": x[0], "v": _r(x[1], 1), "total": len(x) > 2} for x in bridge],
        "flows": None, "inputs": inputs, "fixed": _lines(fixed, note=True), "needs": needs, "grids": [grid], "scenarios": None,
        "multiples": {"title": "What you pay, and what our value implies", "cols": ["At the price", "At our value"], "fc": None, "rows": [
            _row("Price to book, the bank alone", [res.pb_implied_by_price, res.justified_pb_lr], "x2", note="At our value: the fair multiple in the long run"),
            _row(f"Price to earnings, {cols[H - 1]}", [res.price * vi.shares / der["pat"][-1], res.value_per_share * vi.shares / der["pat"][-1]], "x1")]},
        "subs": subs, "peers": peers, "checks": checks, "chain": [dict(zip(("tab", "name", "q", "out", "sheet"), x)) for x in chain], "limits": BANK_LIMITS, "warnings": res.warnings,
        "levers": [
            _lever("ke_delta", "lever", "Cost of equity", ked, 0, -0.04, 0.04, 0.0025, "wacc", f"We use {_pct(ke, 2)}" + (f"; the price needs {_pct(i_ke)}" if i_ke is not None else "")),
            _lever("long_run_roe", "input", "Return on equity, long run", vi.long_run_roe, vi0.long_run_roe, 0.10, 0.24, 0.005, "p1", f"The price needs {_pct(i_roe)}" if i_roe is not None else ""),
            _lever("terminal_growth", "input", "Growth for ever", vi.terminal_growth, vi0.terminal_growth, 0.02, 0.07, 0.0025, "p2", f"The riskless rate is {_pct(vi.risk_free_rate, 2)}"),
            _lever("growth_delta", "lever", "Loan and deposit growth, each year", lv.get("growth_delta", 0), 0, -0.05, 0.05, 0.005, "pp", "Added to both, so the funding mix holds"),
            _lever("nim_delta", "lever", "Net interest margin, each year", lv.get("nim_delta", 0), 0, -0.005, 0.005, 0.0005, "pp2", f"We use {_pct(d['nim'][0], 2)} rising to {_pct(d['nim'][-1], 2)}"),
            _lever("credit_cost_delta", "lever", "Credit cost, each year", lv.get("credit_cost_delta", 0), 0, -0.003, 0.01, 0.0005, "pp2", f"We use {_pct(d['credit_cost'][0], 2)} of average loans")],
    }
    if static:
        data = {int(y): {s: kv for s, kv in v.items() if isinstance(kv, dict)} for y, v in rep.items()}
        out.update({"reported": _reported_tables(h.years, data, lambda y, s: rep[str(y)].get("source", ""), {}), "reported_basis": "Standalone accounts, Indian GAAP, ₹ crore", "flags": None, "segment_source": None,
                    "glance": gl.glance("bank", gl.bank_rows(h), cost=vi0.risk_free_rate + vi0.beta * vi0.equity_risk_premium)})
    return out


def is_bank(base: str) -> bool:
    return json.load(open(os.path.join(base, "project.json"), encoding="utf-8")).get("company", {}).get("engine") == "bank"


def company_workspace(base: str, case: Optional[Case] = None, static: bool = True, loaded=None) -> Dict:
    bank = is_bank(base)
    w = bank_workspace(base, case, static, loaded) if bank else fcff_workspace(base, case, static, loaded)
    if static:
        w["market"] = market(base)
        try:
            w["content"] = content(base, bank)
        except Exception as e:      # a broken narrative must not hide the model
            w["content"] = {"error": str(e)}
    return w
