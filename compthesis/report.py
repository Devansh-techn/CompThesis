"""Equity research report generator: full report and one-page summary (HTML -> PDF via headless Chromium).

Every number in the text, tables and charts comes from the same engine run as the Excel model, so the report
cannot drift from the model. Narrative text lives in the project's report_content.json and refers to model
figures through {{placeholders}}; an unknown placeholder stops the build.

Usage:  python -m compthesis report data/asian_paints/project.json --out out
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
from typing import Dict, List, Optional

from jinja2 import Environment

from .analytics import implied_growth_cagr, implied_terminal_growth, implied_wacc, multiples
from .comps import implied_values, load_peers, medians, peer_rows, ranges, subject_row
from .forecast import forecast
from .ratios import ratios
from .schema import load_project
from .valuation import DEFAULT_SCENARIOS, run_dcf, run_scenarios

PLACEHOLDER = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")


def _pct(x, d=1):
    return f"{x * 100:.{d}f}%"


def _inr(x, d=0):
    return f"₹{x:,.{d}f}"


def _num(x, d=0):
    return f"{x:,.{d}f}"


def _mult(x, d=1):
    return f"{x:.{d}f}x"


class ReportData:
    """Runs the engine once and exposes every figure the report needs."""

    def __init__(self, project_path: str):
        self.project_path = project_path
        base = os.path.dirname(os.path.abspath(project_path))
        self.p = p = load_project(project_path)
        raw = json.load(open(project_path, encoding="utf-8"))
        self.cfg = raw.get("report", {})
        self.content = json.load(open(os.path.join(base, "report_content.json"), encoding="utf-8"))
        self.fin = forecast(p.hist, p.drivers)
        self.res = run_dcf(self.fin, p.valuation)
        self.scen, self.weighted = run_scenarios(p.hist, p.drivers, p.valuation, p.scenarios or DEFAULT_SCENARIOS)
        self.rat = ratios(self.fin)
        self.mult = multiples(self.fin, self.res)
        self.implied_g = implied_terminal_growth(self.fin, p.valuation)
        self.implied_wacc = implied_wacc(self.fin, p.valuation)
        self.implied_cagr = implied_growth_cagr(p.hist, p.drivers, p.valuation, 10)
        self.peers = load_peers(p.peers_path) if p.peers_path else None
        if self.peers:
            self.prow = peer_rows(self.peers)
            self.sub = subject_row(p.company, self.fin, self.res, self.peers["statutory_tax_rate_for_normalisation"])
            self.med = medians(self.prow)
            self.rng = ranges(self.prow)
            self.ival = implied_values(self.sub, self.med, self.res)
            lo = {"ev_ebitda": self.rng["ev_ebitda"][0], "pe": self.rng["pe"][0], "pb": self.rng["pb"][0]}
            hi = {"ev_ebitda": self.rng["ev_ebitda"][1], "pe": self.rng["pe"][1], "pb": self.rng["pb"][1]}
            self.ival_lo = implied_values(self.sub, lo, self.res)
            self.ival_hi = implied_values(self.sub, hi, self.res)
        mk = os.path.join(base, "market")
        self.market_meta = json.load(open(os.path.join(mk, "market_meta.json"), encoding="utf-8"))
        self.shareholding = self.market_meta.get("shareholding") or self.market_meta.get("shareholding_sep_2026")
        self.short = self.content.get("short_name") or p.company.replace(" Limited", "")
        rows = list(csv.DictReader(open(os.path.join(mk, "prices_daily.csv"), encoding="utf-8")))
        pcol = "close" if rows and "close" in rows[0] else [k for k in rows[0] if k not in ("date", "nifty50_close")][0]
        self.prices = [(dt.date.fromisoformat(r["date"]), float(r[pcol]),
                        float(r["nifty50_close"]) if r["nifty50_close"] else None) for r in rows]
        self.facts = self._facts()

    # ---------- helpers ----------
    def idx(self, year: int) -> int:
        return self.fin.years.index(year)

    def r(self, key: str, year: int) -> float:
        return self.fin.r[key][self.idx(year)]

    def ret(self, days: int):
        last = self.prices[-1]
        target = last[0] - dt.timedelta(days=days)
        prior = [x for x in self.prices if x[0] <= target]
        if not prior:
            return None, None
        p0 = prior[-1]
        ri = (last[2] / p0[2] - 1) if (last[2] and p0[2]) else None
        return last[1] / p0[1] - 1, ri

    def eps(self, year: int) -> float:
        return self.r("net_income_owners", year) / self.res.shares

    # ---------- facts for placeholders ----------
    def _facts(self) -> Dict[str, str]:
        p, res, fin = self.p, self.res, self.fin
        H = fin.n_hist
        y0, yl, yf1, yN = fin.years[0], fin.years[H - 1], fin.years[H], fin.years[-1]
        seg = p.segments
        ns = sum(seg.base.values()) if seg else None
        nd = res.cash + res.investments - res.total_debt
        st = res.stage2 or {}
        f = {
            "price": _inr(res.price, 2), "target": _inr(res.value_per_share), "upside": _pct(res.upside),
            "rating": res.rating, "weighted": _inr(self.weighted), "bull": _inr(self.scen[1].dcf.value_per_share),
            "bear": _inr(self.scen[2].dcf.value_per_share),
            "wacc": _pct(res.wacc, 2), "ke": _pct(res.ke, 2), "g": _pct(res.terminal_growth),
            "rf": _pct(p.valuation.risk_free_rate, 2), "beta": f"{p.valuation.beta:.2f}",
            "erp": _pct(p.valuation.equity_risk_premium, 2), "ronic": _pct(p.valuation.ronic or 0, 0),
            "ronic_start": _pct(st["ronic_start"][0], 0) if st else "n/a",
            "g_start": _pct(fin.drivers["revenue_growth"][-1]),
            "implied_g": _pct(self.implied_g) if self.implied_g else "n/a",
            "implied_wacc": _pct(self.implied_wacc) if self.implied_wacc else "n/a",
            "implied_cagr": _pct(self.implied_cagr, 0) if self.implied_cagr else "n/a",
            "ap_ev_ebitda_ttm": _mult(self.mult["ev_ebitda_trailing"]), "ap_pe_ttm": _mult(self.mult["pe_trailing"]),
            "rev_fy22": _num(fin.r["revenue"][0]), "rev_fy26": _num(self.r("revenue", yl)),
            "rev_cagr_fy22_26": _pct((self.r("revenue", yl) / fin.r["revenue"][0]) ** (1 / (H - 1)) - 1),
            "rev_g_fy27": _pct(self.r("revenue", yf1) / self.r("revenue", yl) - 1),
            "gm_fy22": _pct(self.rat["gross_margin"][0]), "gm_fy26": _pct(self.rat["gross_margin"][H - 1]),
            "sga_fy22": _pct(fin.r["sga"][0] / fin.r["revenue"][0]), "sga_fy26": _pct(self.r("sga", yl) / self.r("revenue", yl)),
            "ebitda_m_fy22": _pct(self.rat["ebitda_margin"][0]), "ebitda_m_fy26": _pct(self.rat["ebitda_margin"][H - 1]),
            "ebitda_m_fy27": _pct(self.rat["ebitda_margin"][H]), "ebitda_m_fy31": _pct(self.rat["ebitda_margin"][-1]),
            "roe_fy26": _pct(self.rat["roe"][H - 1]), "roce_fy26": _pct(self.rat["roce"][H - 1]),
            "cfo_fy26": _num(self.r("cfo", yl)), "cfo_fy25": _num(self.r("cfo", yl - 1)),
            "capex_fy24": _num(self.r("capex", yl - 2)), "net_cash_fy26": _num(nd),
            "price_date": self.prices[-1][0].strftime("%d %b %Y"),
            "beyond_share": _pct(res.tv_share_of_ev, 0), "tv_only_share": _pct(res.terminal_only_share, 0),
        }
        if seg:
            keys = self.content.get("segment_keys") or {f"seg{i + 1}": n for i, n in enumerate(seg.names)}
            for k, nm in keys.items():
                f[f"{k}_sales"] = _num(seg.base[nm], 1)
                f[f"{k}_share"] = _pct(seg.base[nm] / ns)
        if self.peers:
            f.update({"peer_val_ev": _inr(self.ival["ev_ebitda"]), "peer_val_pe": _inr(self.ival["pe"]),
                      "prem_ev": _pct(self.sub.ev_ebitda / self.med["ev_ebitda"] - 1, 0),
                      "prem_pe": _pct(self.sub.pe / self.med["pe"] - 1, 0),
                      "med_ev": _mult(self.med["ev_ebitda"]), "med_pe": _mult(self.med["pe"])})
        return f

    def fill(self, text: str) -> str:
        def sub(m):
            k = m.group(1)
            if k not in self.facts:
                raise KeyError(f"Unknown report placeholder {{{{{k}}}}}")
            return self.facts[k]
        return PLACEHOLDER.sub(sub, text)


# ---------------------------------------------------------------- tables
def key_financials(d: ReportData) -> Dict:
    fin = d.fin
    H = fin.n_hist
    years = fin.years[H - 3:H + 2]
    mev = d.mult["market_ev"]
    mcap = d.res.price * d.res.shares
    rows = [
        ("Revenue (₹ cr)", [_num(d.r("revenue", y)) for y in years]),
        ("Revenue growth", [_pct(d.r("revenue", y) / d.r("revenue", y - 1) - 1) for y in years]),
        ("EBITDA (₹ cr)", [_num(d.r("ebitda", y)) for y in years]),
        ("EBITDA margin", [_pct(d.r("ebitda", y) / d.r("revenue", y)) for y in years]),
        ("Owners' PAT (₹ cr)", [_num(d.r("net_income_owners", y)) for y in years]),
        ("EPS (₹)", [_num(d.eps(y), 1) for y in years]),
        ("P/E at current price", [_mult(mcap / d.r("net_income_owners", y)) for y in years]),
        ("EV/EBITDA at current price", [_mult(mev / d.r("ebitda", y)) for y in years]),
        ("ROE", [_pct(d.rat["roe"][d.idx(y)]) for y in years]),
    ]
    return {"years": [f"FY{y % 100}{'A' if d.idx(y) < H else 'E'}" for y in years], "rows": rows}


def statements(d: ReportData) -> Dict:
    fin = d.fin
    H = fin.n_hist
    ys = fin.years
    cols = [f"FY{y % 100}{'A' if i < H else 'E'}" for i, y in enumerate(ys)]

    def row(label, key, fmt=_num, bold=False):
        return {"label": label, "vals": [fmt(fin.r[key][i]) for i in range(fin.n)], "bold": bold}

    def row_fn(label, fn, bold=False):
        return {"label": label, "vals": [fn(i) for i in range(fin.n)], "bold": bold}
    inc = [row("Revenue", "revenue", bold=True), row("EBITDA", "ebitda", bold=True),
           row_fn("  EBITDA margin", lambda i: _pct(fin.r["ebitda"][i] / fin.r["revenue"][i])),
           row("Depreciation", "depreciation"), row("EBIT", "ebit"), row("Other income", "other_income"),
           row("Interest", "interest_expense"), row("Share of associates", "share_of_associates"),
           row("Exceptional items", "exceptional_items"), row("Profit before tax", "pbt"), row("Tax", "tax_expense"),
           row("Net income", "net_income", bold=True), row("Owners' net income", "net_income_owners", bold=True),
           row_fn("EPS (₹)", lambda i: _num(fin.r["net_income_owners"][i] / d.res.shares, 1))]
    bal = [row_fn("Cash + treasury investments", lambda i: _num(fin.r["cash"][i] + fin.r["investments"][i])),
           row("Net working capital", "nwc"), row("Net PP&E (incl. ROU, CWIP)", "net_ppe"),
           row("Total assets", "total_assets", bold=True), row("Total debt (incl. leases)", "total_debt"),
           row("Total equity", "equity", bold=True)]
    cf = [row("Cash flow from operations", "cfo", bold=True), row("Capex (incl. ROU)", "capex"),
          row_fn("Free cash flow (CFO - capex)", lambda i: _num(fin.r["cfo"][i] - fin.r["capex"][i])),
          row("Dividends paid", "dividends_paid"), row("Net borrowings", "net_borrowings")]
    rt = d.rat

    def rr(label, key, fmt=_pct):
        return {"label": label, "vals": [fmt(rt[key][i]) if rt[key][i] is not None else "–" for i in range(fin.n)], "bold": False}
    ratio_rows = [rr("Gross margin", "gross_margin"), rr("EBITDA margin", "ebitda_margin"), rr("ROE", "roe"),
                  rr("ROCE", "roce"), rr("Receivable days", "receivable_days", lambda x: _num(x)),
                  rr("Inventory days", "inventory_days", lambda x: _num(x)), rr("Payable days", "payable_days", lambda x: _num(x)),
                  rr("Cash conversion cycle (days)", "cash_conversion_cycle", lambda x: _num(x)),
                  rr("Net debt / EBITDA", "net_debt_to_ebitda", lambda x: f"{x:.2f}")]
    return {"cols": cols, "income": inc, "balance": bal, "cash": cf, "ratios": ratio_rows, "n_hist": H}


def _scen_desc(sc) -> str:
    parts = [(lab, v) for lab, v in (("revenue growth", sc.growth_delta), ("COGS", sc.cogs_delta), ("WACC", sc.wacc_delta),
                                     ("terminal growth", sc.tg_delta)) if abs(v) > 1e-12]
    return ", ".join(f"{lab} {v * 100:+.1f}pp" for lab, v in parts) or "base case"


def valuation_tables(d: ReportData) -> Dict:
    res, vi = d.res, d.p.valuation
    wacc_rows = [("Risk-free rate (G-sec less default spread)", _pct(vi.risk_free_rate, 2)), ("Beta", f"{vi.beta:.2f}"),
                 ("Equity risk premium", _pct(vi.equity_risk_premium, 2)), ("Cost of equity", _pct(res.ke, 2)),
                 ("Pre-tax cost of debt", _pct(vi.pre_tax_cost_of_debt, 2)), ("Weight of equity", _pct(res.weight_equity)),
                 ("WACC", _pct(res.wacc, 2)), ("Terminal growth", _pct(res.terminal_growth)),
                 ("Terminal return on new capital", _pct(vi.ronic or 0, 0)), ("Fade years", str(vi.fade_years))]
    dcf_rows = [("PV of FCFF, FY27-FY31 (explicit)", _num(res.sum_pv_fcff)), ("PV of FCFF, fade years", _num(res.pv_stage2)),
                ("PV of terminal value", _num(res.pv_terminal_value)), ("Enterprise value", _num(res.enterprise_value)),
                ("Less debt incl. leases", _num(-res.total_debt)), ("Add cash and treasury investments", _num(res.cash + res.investments)),
                ("Add associates (" + ("dividend discount" if vi.associates_method == "ddm" else "book value") + ")", _num(res.investments_in_associates)),
                ("Less non-controlling interest", _num(-res.minority_interest)), ("Less other debt-like items", _num(-res.other_debt_like)),
                ("Equity value", _num(res.equity_value)), ("Value per share at 31 Mar 2026", _inr(res.value_per_share_fye, 0)),
                (f"Value per share at {d.facts['price_date']} (rolled forward, less dividends)", _inr(res.value_per_share, 0))]
    sens = {"waccs": [_pct(w, 1) for w in res.sensitivity_waccs], "gs": [_pct(g, 1) for g in res.sensitivity_gs],
            "grid": [[_num(v) if v is not None else "n/a" for v in row] for row in res.sensitivity]}
    scen = [{"name": o.scenario.name, "prob": _pct(o.scenario.probability, 0),
             "desc": _scen_desc(o.scenario),
             "vps": _inr(o.dcf.value_per_share), "up": _pct(o.dcf.upside, 0)} for o in d.scen]
    comps = None
    if d.peers:
        names = [d.p.company.replace(" Limited", "")] + [r.name for r in d.prow]
        rws = [d.sub] + d.prow
        comps = {"rows": [{"name": n, "excluded": (i > 0 and not r.include),
                           "vals": [_mult(r.ev_ebitda), _mult(r.ev_sales), _mult(r.pe), _mult(r.pb), _pct(r.ebitda_margin),
                                    _pct(r.roe), _pct(r.revenue_growth) if r.revenue_growth is not None else "n/a",
                                    _num(r.market_cap)]}
                          for i, (n, r) in enumerate(zip(names, rws))],
                 "median": [_mult(d.med["ev_ebitda"]), _mult(d.med["ev_sales"]), _mult(d.med["pe"]), _mult(d.med["pb"]),
                            _pct(d.med["ebitda_margin"]), _pct(d.med["roe"]), "", ""],
                 "implied": [("Peer-median EV/EBITDA", _mult(d.med["ev_ebitda"]), _inr(d.ival["ev_ebitda"]),
                              f"{_inr(d.ival_lo['ev_ebitda'])}-{_inr(d.ival_hi['ev_ebitda'])}"),
                             ("Peer-median P/E", _mult(d.med["pe"]), _inr(d.ival["pe"]),
                              f"{_inr(d.ival_lo['pe'])}-{_inr(d.ival_hi['pe'])}"),
                             ("Peer-median P/B", _mult(d.med["pb"], 2), _inr(d.ival["pb"]),
                              f"{_inr(d.ival_lo['pb'])}-{_inr(d.ival_hi['pb'])}")]}
    weights = ", ".join(f"{o.scenario.probability:.0%} {o.scenario.name.lower()}" for o in d.scen)
    return {"wacc": wacc_rows, "dcf": dcf_rows, "sens": sens, "scen": scen, "comps": comps, "weights": weights}


def segment_table(d: ReportData) -> Dict:
    seg = d.p.segments
    if not seg:
        return None
    fc = seg.forecast(d.p.hist["revenue"][-1])
    H = d.fin.n_hist
    yrs = [d.fin.years[H - 2], d.fin.years[H - 1]] + d.fin.years[H:]
    cols = [f"FY{y % 100}{'A' if i < 2 else 'E'}" for i, y in enumerate(yrs)]
    rows = []
    for nm in seg.names:
        hist = [seg.history[nm][yrs[0]], seg.history[nm][yrs[1]]]
        rows.append({"label": nm, "vals": [_num(v) for v in hist + fc[nm]], "bold": True})
        g = seg.segment_growth(nm)
        rows.append({"label": "  growth", "vals": [""] + [_pct(hist[1] / hist[0] - 1)] + [_pct(x) for x in g], "bold": False})
        if seg.kinds[nm] == "volume_price":
            rows.append({"label": "  of which volume", "vals": ["", ""] + [_pct(x) for x in seg.inputs[nm]["volume"]], "bold": False})
            rows.append({"label": "  of which price/mix", "vals": ["", ""] + [_pct(x) for x in seg.inputs[nm]["price_mix"]], "bold": False})
    tot_h = [sum(seg.history[nm][yrs[0]] for nm in seg.names), sum(seg.history[nm][yrs[1]] for nm in seg.names)]
    rows.append({"label": "Total net sales", "vals": [_num(v) for v in tot_h + fc["net_sales"]], "bold": True})
    rows.append({"label": "Revenue from operations", "vals": [_num(d.r("revenue", yrs[0])), _num(d.r("revenue", yrs[1]))]
                 + [_num(v) for v in fc["revenue"]], "bold": True})
    return {"cols": cols, "rows": rows}


# ---------------------------------------------------------------- charts
def charts(d: ReportData) -> Dict[str, str]:
    from . import report_charts as ch      # matplotlib: only needed to build a PDF, so the web app does without it
    out = {}
    last = d.prices[-1][0]
    yr = [x for x in d.prices if x[0] >= last - dt.timedelta(days=365) and x[2]]
    out["price"] = ch.price_vs_index([x[0] for x in yr], [x[1] for x in yr], [x[2] for x in yr], d.short, "Nifty 50")
    sh = d.shareholding
    out["shareholding"] = ch.hbar(["Promoters", "Domestic institutions", "Foreign institutions", "Public and others"],
                                  [sh["promoters"], sh["dii"], sh["fii"], sh["public"] + sh["others"]], w=3.3, h=1.35)
    fin = d.fin
    H = fin.n_hist
    yl = [f"FY{y % 100}" for y in fin.years]
    out["revenue"] = ch.bars_actual_forecast(yl, fin.r["revenue"], H, "Revenue (₹ crore)", label_every=2)
    out["margin"] = ch.line_actual_forecast(yl, [fin.r["ebitda"][i] / fin.r["revenue"][i] for i in range(fin.n)], H,
                                            "EBITDA margin", fmt="{:.1f}")
    seg = d.p.segments
    if seg:
        tot = sum(seg.base.values())
        lab = d.content.get("segment_labels", {})
        out["mix"] = ch.hbar([lab.get(n, n) for n in seg.names], [seg.base[n] / tot for n in seg.names],
                             w=3.3, h=1.1)
    qv = d.content.get("quarterly_volume")
    if qv:
        out["volume"] = ch.quarterly_bars([l.replace(" ", "\n") for l in qv["labels"]], qv["values"], "Volume growth, YoY")
    if d.peers:
        pl = d.content.get("peer_labels", {})
        names = [d.short] + [pl.get(r.name, r.name) for r in d.prow]
        rws = [d.sub] + d.prow
        out["peer_ev"] = ch.peer_bars(names, [r.ev_ebitda for r in rws], 0, "{:.1f}x", median=d.med["ev_ebitda"])
        out["peer_roe"] = ch.peer_bars(names, [r.roe * 100 for r in rws], 0, "{:.1f}%", median=d.med["roe"] * 100)
    rows = [{"label": "52-week trading range", "low": d.market_meta["fifty_two_week_low"], "high": d.market_meta["fifty_two_week_high"],
             "color": ch.GRID}]
    if d.peers:
        rows += [{"label": "Peers: EV/EBITDA (min-max)", "low": d.ival_lo["ev_ebitda"], "high": d.ival_hi["ev_ebitda"],
                  "mid": d.ival["ev_ebitda"]},
                 {"label": "Peers: P/E (min-max)", "low": d.ival_lo["pe"], "high": d.ival_hi["pe"], "mid": d.ival["pe"]}]
    rows += [{"label": "DCF: bear to bull scenario", "low": d.scen[2].dcf.value_per_share, "high": d.scen[1].dcf.value_per_share,
              "mid": d.res.value_per_share, "color": ch.SOFT},
             {"label": "DCF: WACC ±1pp, g ±1pp", "low": min(min(v for v in r_ if v) for r_ in d.res.sensitivity),
              "high": max(max(v for v in r_ if v) for r_ in d.res.sensitivity), "mid": d.res.value_per_share, "color": ch.SOFT, "mid_label": False}]
    out["football"] = ch.football_field(rows, d.res.price, w=4.4, h=2.5)
    out["football_cover"] = ch.football_field(rows, d.res.price, w=4.6, h=2.15)
    out["evmix"] = ch.ev_composition([("Explicit FY27-31", d.res.sum_pv_fcff), ("Fade years", d.res.pv_stage2),
                                      ("Terminal value", d.res.pv_terminal_value)])
    return out


# ---------------------------------------------------------------- render
def build_context(d: ReportData) -> Dict:
    c = d.content
    fill = d.fill
    r1, i1 = d.ret(365)
    r3, i3 = d.ret(3 * 365)
    r5, i5 = d.ret(5 * 365)
    shares_cr = d.res.shares
    ctx = {
        "c": c, "f": d.facts, "author": d.cfg.get("author"), "platform": d.cfg.get("platform", "CompThesis"),
        "report_date": dt.date.fromisoformat(d.cfg.get("date")).strftime("%d %B %Y") if d.cfg.get("date") else dt.date.today().strftime("%d %B %Y"),
        "headline": fill(c["headline"]),
        "thesis": [{"title": t["title"], "text": fill(t["text"])} for t in c["thesis"]],
        "company": [fill(x) for x in c["company"]], "industry": [fill(x) for x in c["industry"]],
        "financials": [fill(x) for x in c["financials"]], "forecast_intro": fill(c["forecast_intro"]),
        "valuation_intro": fill(c["valuation_intro"]),
        "risks_upside": [fill(x) for x in c["risks_upside"]], "risks_downside": [fill(x) for x in c["risks_downside"]],
        "monitorables": [fill(x) for x in c["monitorables"]],
        "stock": [("Sector", c["sector"]), ("NSE / BSE code", f"{c['nse']} / {c['bse']}"),
                  ("Price", f"{_inr(d.res.price, 2)} ({d.facts['price_date']})"),
                  ("Market cap", f"₹{d.res.price * shares_cr:,.0f} cr"),
                  ("52-week low / high", f"₹{d.market_meta['fifty_two_week_low']:,.0f} / ₹{d.market_meta['fifty_two_week_high']:,.0f}"),
                  ("Diluted shares", f"{shares_cr:.2f} cr"),
                  ("EV/EBITDA, P/E (FY26)", f"{d.facts['ap_ev_ebitda_ttm']}, {d.facts['ap_pe_ttm']}")],
        "returns": [(lab, _pct(a, 1) if a is not None else "n/a", _pct(b, 1) if b is not None else "n/a")
                    for lab, a, b in (("1 year", r1, i1), ("3 years", r3, i3), ("5 years", r5, i5))],
        "kf": key_financials(d), "st": statements(d), "val": valuation_tables(d), "seg": segment_table(d),
        "ch": charts(d), "market_source": d.market_meta["source"],
        "shareholding_source": d.shareholding["source"], "short": d.short,
        "recent": [fill(x) for x in c.get("recent", [])],
        "tieout_labels": "; ".join(t["label"] for t in d.p.reported.mapping.get("tieouts", [])) if d.p.reported else "balance sheet, P&L and cash flow totals",
        "notes": d.p.notes,
    }
    return ctx


def _face() -> str:
    """The headline face of the web app, carried inside the page so the PDF looks the same on every machine."""
    import base64
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "tiro-devanagari-hindi-latin-400-normal.woff2"), "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    return f"@font-face {{ font-family: 'Tiro Devanagari Hindi'; src: url(data:font/woff2;base64,{b64}) format('woff2'); }}\n"


CSS = _face() + r"""
@page { size: A4; margin: 14mm 13mm 16mm 13mm; }
* { box-sizing: border-box; }
body { font-family: 'Source Sans 3', 'Source Sans Pro', 'DejaVu Sans', sans-serif; color: #15231d; font-size: 9.2pt;
       line-height: 1.38; margin: 0; font-variant-numeric: tabular-nums; }
h1, h2, .sub, .rating .r { font-family: 'Tiro Devanagari Hindi', 'Source Serif 4', serif; font-weight: 400; }
h1 { font-size: 23pt; line-height: 1.15; margin: 2px 0 0; }
h2 { font-size: 14pt; margin: 0 0 6px; padding-bottom: 3px; border-bottom: 1.5px solid #15231d; }
h3 { font-size: 9.6pt; margin: 9px 0 3px; color: #15231d; }
p { margin: 0 0 6px; text-align: left; }
.page { page-break-after: always; }
.page:last-child { page-break-after: auto; }
.kicker { font-size: 8.6pt; color: #5d6c64; }
.sub { font-size: 12pt; color: #43524a; margin-top: 2px; }
.top { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #15231d; padding-bottom: 8px; margin-bottom: 10px; }
.rating { text-align: right; }
.rating .r { font-size: 23pt; line-height: 1.15; color: #15231d; }
.rating table { margin-left: auto; }
.grid2 { display: grid; grid-template-columns: 1.25fr 1fr; gap: 14px; }
.grid2e { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.box { background: #eef4ea; padding: 7px 9px; margin-bottom: 8px; }
.box h3 { margin-top: 0; }
table { border-collapse: collapse; width: 100%; font-size: 8.2pt; }
th, td { padding: 2.2px 4px; text-align: right; border-bottom: 0.5px solid #dde6dc; white-space: nowrap; }
th:first-child, td:first-child { text-align: left; }
thead th { border-bottom: 1px solid #15231d; font-weight: 600; color: #15231d; }
td.e, th.e { background: #eef4ea; }
tr.b td { font-weight: 600; }
tr.x td { color: #5d6c64; }
.small { font-size: 7.4pt; color: #5d6c64; }
.headline { font-size: 10.4pt; font-weight: 600; margin: 0 0 8px; }
.thesis h3 { margin: 7px 0 2px; }
.chart { margin: 2px 0 4px; }
.chart svg { width: 100%; height: auto; }
.cap { font-size: 7.6pt; font-weight: 600; color: #15231d; margin-top: 4px; }
.src { font-size: 6.8pt; color: #5d6c64; margin-bottom: 6px; }
ul { margin: 0 0 6px 14px; padding: 0; }
li { margin: 0 0 3px; }
.toc td { border: none; padding: 2px 0; font-size: 9.5pt; text-align: left; }
td.l, th.l { text-align: left; white-space: normal; }
.kv td { border-bottom: 0.5px solid #dde6dc; }
.sens td.c { font-weight: 700; background: #dcead9; }
.disc { font-size: 7.4pt; color: #5d6c64; }
"""

FULL = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{{ c.title }} - equity research</title><style>{{ css|safe }}</style></head><body>
<section class="page">
 <div class="top">
  <div><div class="kicker">Equity research, {{ report_date }}<br>{{ c.sector }}</div><h1>{{ c.title }}</h1><div class="sub">{{ c.subtitle }}</div>
   <div class="small" style="margin-top:4px">{% if author %}Prepared by {{ author }} using {{ platform }}{% else %}Prepared with {{ platform }}{% endif %}</div></div>
  <div class="rating"><div class="kicker">Rating</div><div class="r">{{ f.rating|capitalize }}</div>
   <table class="kv" style="width:auto"><tr><td>Price</td><td>{{ f.price }}</td></tr><tr><td>Fair value (DCF)</td><td><b>{{ f.target }}</b></td></tr>
   <tr><td>Upside / (downside)</td><td>{{ f.upside }}</td></tr><tr><td>Scenario-weighted</td><td>{{ f.weighted }}</td></tr></table></div>
 </div>
 <div class="grid2">
  <div>
   <p class="headline">{{ headline }}</p>
   <div class="thesis">{% for t in thesis %}<h3>{{ t.title }}</h3><p>{{ t.text }}</p>{% endfor %}</div>
   <h3>Valuation summary (₹ per share; diamond = central value, black line = price)</h3>
   <div class="chart">{{ ch.football_cover|safe }}</div>
  </div>
  <div>
   <div class="box"><h3>Stock data</h3><table class="kv">{% for k, v in stock %}<tr><td>{{ k }}</td><td>{{ v }}</td></tr>{% endfor %}</table></div>
   <div class="cap">Share price vs Nifty 50, last 12 months</div><div class="chart">{{ ch.price|safe }}</div>
   <table><thead><tr><th>Absolute return</th><th>{{ short }}</th><th>Nifty 50</th></tr></thead>
   {% for a, b, c2 in returns %}<tr><td>{{ a }}</td><td>{{ b }}</td><td>{{ c2 }}</td></tr>{% endfor %}</table>
   <div class="cap">Shareholding, {{ c.shareholding_label }}</div><div class="chart">{{ ch.shareholding|safe }}</div>
   <div class="cap">Key financials (₹ crore)</div>
   <table><thead><tr><th></th>{% for y in kf.years %}<th class="{{ 'e' if 'E' in y else '' }}">{{ y }}</th>{% endfor %}</tr></thead>
   {% for lab, vals in kf.rows %}<tr><td>{{ lab }}</td>{% for v in vals %}<td class="{{ 'e' if 'E' in kf.years[loop.index0] else '' }}">{{ v }}</td>{% endfor %}</tr>{% endfor %}</table>
   <div class="src">Source: company filings; CompThesis model (E = estimate). Market data: Yahoo Finance; shareholding: {{ c.shareholding_provider }}.</div>
  </div>
 </div>
</section>

<section class="page">
 <h2>Contents</h2>
 <table class="toc">
 {% for n, t in [("1","Investment thesis and valuation summary"),("2","Company overview"),("3","Industry and competition"),("4","Financial analysis, FY22-FY26"),("5",c.recent_title),("6","Forecasts, FY27-FY31"),("7","Valuation"),("8","Risks and what to monitor"),("9","Appendix: financial statements and ratios"),("10","Methodology, sources and disclaimer")] %}
 <tr><td style="width:24px">{{ n }}</td><td>{{ t }}</td></tr>{% endfor %}</table>
 <h2 style="margin-top:16px">1. Investment thesis and valuation summary</h2>
 <p>{{ headline }}</p>
 {% for t in thesis %}<h3>{{ loop.index }}. {{ t.title }}</h3><p>{{ t.text }}</p>{% endfor %}
 <h3>How the valuation methods compare</h3>
 <table><thead><tr><th>Method</th><th>Value per share</th><th>vs price</th><th class="l">Basis</th></tr></thead>
 <tr class="b"><td>DCF, base case</td><td>{{ f.target }}</td><td>{{ f.upside }}</td><td class="l">Three-stage FCFF; WACC {{ f.wacc }}; g {{ f.g }}</td></tr>
 {% for s in val.scen %}{% if s.name != 'Base' %}<tr><td>DCF, {{ s.name|lower }} case</td><td>{{ s.vps }}</td><td>{{ s.up }}</td><td class="l">{{ s.desc }}</td></tr>{% endif %}{% endfor %}
 <tr><td>DCF, probability-weighted</td><td>{{ f.weighted }}</td><td></td><td class="l">{{ val.weights }}</td></tr>
 {% if val.comps %}{% for lab, m, v, rg in val.comps.implied[:2] %}<tr><td>{{ lab }}</td><td>{{ v }}</td><td></td><td class="l">{{ m }}; peer range {{ rg }}</td></tr>{% endfor %}{% endif %}
 </table>
 <p class="small" style="margin-top:6px">Rating rule: BUY if fair value is at least 15% above the price, SELL if at least 10% below, otherwise HOLD. Fair value is the base-case DCF; {% if val.comps %}peer multiples are a cross-check{% else %}the reverse DCF is the cross-check{% endif %}.</p>
</section>

<section class="page">
 <h2>2. Company overview</h2>
 <div class="grid2"><div>{% for p in company %}<p>{{ p }}</p>{% endfor %}</div>
 <div><div class="cap">FY26 net sales by business</div><div class="chart">{{ ch.mix|safe }}</div>
 <div class="src">{{ c.mix_source }}</div>
 <div class="box"><h3>Facts</h3><table class="kv">{% for k, v in c.facts %}<tr><td>{{ k }}</td><td>{{ v }}</td></tr>{% endfor %}</table>
 <div class="src">{{ c.facts_source }}</div></div>
 </div></div>
 <h2 style="margin-top:10px">3. Industry and competition</h2>
 <div class="grid2"><div>{% for p in industry %}<p>{{ p }}</p>{% endfor %}
 <p class="src">{{ c.industry_source }}</p></div>
 <div>{% if ch.peer_ev %}<div class="cap">EV/EBITDA, FY26</div><div class="chart">{{ ch.peer_ev|safe }}</div>
 <div class="cap">Return on equity, FY26 (normalised)</div><div class="chart">{{ ch.peer_roe|safe }}</div>
 <div class="src">{{ c.peer_chart_note }}</div>{% endif %}
 {% if c.side_table %}<div class="cap">{{ c.side_table.title }}</div><table><thead><tr>{% for h in c.side_table.head %}<th>{{ h }}</th>{% endfor %}</tr></thead>
 {% for r in c.side_table.rows %}<tr>{% for v in r %}<td>{{ v }}</td>{% endfor %}</tr>{% endfor %}</table><div class="src">{{ c.side_table.source }}</div>{% endif %}</div></div>
</section>

<section class="page">
 <h2>4. Financial analysis, FY22-FY26</h2>
 <div class="grid2"><div>{% for p in financials %}<p>{{ p }}</p>{% endfor %}</div>
 <div><div class="cap">Revenue, actual and forecast</div><div class="chart">{{ ch.revenue|safe }}</div>
 <div class="cap">EBITDA margin (excluding other income), %</div><div class="chart">{{ ch.margin|safe }}</div>
 <div class="src">Dark = actual, light/dashed = CompThesis forecast.</div></div></div>
 <h3>Key ratios</h3>
 <table><thead><tr><th></th>{% for c2 in st.cols %}<th class="{{ 'e' if loop.index0 >= st.n_hist else '' }}">{{ c2 }}</th>{% endfor %}</tr></thead>
 {% for r in st.ratios %}<tr><td>{{ r.label }}</td>{% for v in r.vals %}<td class="{{ 'e' if loop.index0 >= st.n_hist else '' }}">{{ v }}</td>{% endfor %}</tr>{% endfor %}</table>
 <p class="src">Ratios on the standardised model: EBITDA excludes other income; leases are debt. {{ c.ratio_note }} ROE uses average equity; ROCE = EBIT / (equity + debt).</p>
 <h2 style="margin-top:10px">5. {{ c.recent_title }}</h2>
 <div class="grid2"><div>{% for p in recent %}<p>{{ p }}</p>{% endfor %}
 <p class="src">{{ c.recent_source }}</p></div>
 <div>{% if ch.volume %}<div class="cap">{{ c.quarterly_volume.title }}</div><div class="chart">{{ ch.volume|safe }}</div>
 <div class="src">{{ c.quarterly_volume.source }}.</div>{% endif %}</div></div>
</section>

<section class="page">
 <h2>6. Forecasts, FY27-FY31</h2>
 <p>{{ forecast_intro }}</p>
 {% if seg %}<h3>Revenue build by business (₹ crore)</h3>
 <table><thead><tr><th></th>{% for c2 in seg.cols %}<th class="{{ 'e' if 'E' in c2 else '' }}">{{ c2 }}</th>{% endfor %}</tr></thead>
 {% for r in seg.rows %}<tr class="{{ 'b' if r.bold else '' }}"><td>{{ r.label }}</td>{% for v in r.vals %}<td class="{{ 'e' if 'E' in seg.cols[loop.index0] else '' }}">{{ v }}</td>{% endfor %}</tr>{% endfor %}</table>
 <p class="src">{{ c.segment_note }}</p>{% endif %}
 <h3>Income statement summary (₹ crore)</h3>
 <table><thead><tr><th></th>{% for c2 in st.cols %}<th class="{{ 'e' if loop.index0 >= st.n_hist else '' }}">{{ c2 }}</th>{% endfor %}</tr></thead>
 {% for r in st.income %}<tr class="{{ 'b' if r.bold else '' }}"><td>{{ r.label }}</td>{% for v in r.vals %}<td class="{{ 'e' if loop.index0 >= st.n_hist else '' }}">{{ v }}</td>{% endfor %}</tr>{% endfor %}</table>
 <h3>Key assumptions and their basis</h3>
 <table><thead><tr><th>Driver</th><th style="text-align:left">Basis (full text in the model)</th></tr></thead>
 {% for k, lab in [("cogs_pct","COGS % of revenue"),("sga_pct","SG&A % of revenue"),("capex_pct","Capex % of revenue"),("inventory_days","Inventory days"),("payable_days","Payable days"),("tax_rate","Tax rate"),("payout","Payout")] %}
 <tr><td>{{ lab }}</td><td style="text-align:left;white-space:normal">{{ notes.get(k, '') }}</td></tr>{% endfor %}</table>
</section>

<section class="page">
 <h2>7. Valuation</h2>
 <p>{{ valuation_intro }}</p>
 <div class="grid2e"><div><h3>Cost of capital and long-run assumptions</h3><table class="kv">{% for k, v in val.wacc %}<tr><td>{{ k }}</td><td>{{ v }}</td></tr>{% endfor %}</table></div>
 <div><h3>DCF to value per share (₹ crore)</h3><table class="kv">{% for k, v in val.dcf %}<tr class="{{ 'b' if k in ['Enterprise value','Equity value'] or 'rolled' in k else '' }}"><td>{{ k }}</td><td>{{ v }}</td></tr>{% endfor %}</table></div></div>
 <div class="cap">Where the enterprise value comes from</div><div class="chart">{{ ch.evmix|safe }}</div>
 <p class="small">{{ f.beyond_share }} of the value sits beyond FY31 ({{ f.tv_only_share }} in the terminal value alone). That is normal for a long-lived, high-return franchise, and it is why we show the fade and terminal assumptions explicitly and test them below.</p>
 <div class="grid2e"><div><h3>Sensitivity: value per share (₹)</h3>
 <table class="sens"><thead><tr><th>g \ WACC</th>{% for w in val.sens.waccs %}<th>{{ w }}</th>{% endfor %}</tr></thead>
 {% for row in val.sens.grid %}{% set ri = loop.index0 %}<tr><td>{{ val.sens.gs[ri] }}</td>{% for v in row %}<td class="{{ 'c' if ri == 2 and loop.index0 == 2 else '' }}">{{ v }}</td>{% endfor %}</tr>{% endfor %}</table></div>
 <div><h3>Scenarios</h3><table><thead><tr><th>Scenario</th><th>Weight</th><th>Value</th><th>vs price</th></tr></thead>
 {% for s in val.scen %}<tr><td>{{ s.name }}</td><td>{{ s.prob }}</td><td>{{ s.vps }}</td><td>{{ s.up }}</td></tr>{% endfor %}
 <tr class="b"><td>Weighted</td><td>100%</td><td>{{ f.weighted }}</td><td></td></tr></table>
 <p class="small" style="margin-top:4px">{% for s in val.scen %}{% if s.name != "Base" %}{{ s.name }}: {{ s.desc }}. {% endif %}{% endfor %}</p></div></div>
 {% if val.comps %}<h3>Peer comparison (FY26 actuals, prices at 22 Dec 2026)</h3>
 <table><thead><tr><th>Company</th><th>EV/EBITDA</th><th>EV/Sales</th><th>P/E</th><th>P/B</th><th>EBITDA margin</th><th>ROE</th><th>Revenue growth</th><th>Market cap (₹ cr)</th></tr></thead>
 {% for r in val.comps.rows %}<tr class="{{ 'b' if loop.index0 == 0 else ('x' if r.excluded else '') }}"><td>{{ r.name }}{{ ' (excluded)' if r.excluded else '' }}</td>{% for v in r.vals %}<td>{{ v }}</td>{% endfor %}</tr>{% endfor %}
 <tr class="b"><td>Peer median</td>{% for v in val.comps.median %}<td>{{ v }}</td>{% endfor %}</tr></table>
 <p class="src">P/E on owners' profit with exceptional items normalised at the 25.17% statutory tax rate. {{ c.peer_table_note }}</p>{% endif %}
 <h3>What the current price implies</h3>
 <p>Holding everything else in our model, {{ f.price }} requires a {{ f.implied_wacc }} cost of capital instead of {{ f.wacc }}, or {{ f.implied_g }} terminal growth with the reinvestment that growth needs, or about {{ f.implied_cagr }} revenue growth a year for ten years at FY31 margins. The market is pricing a long run of growth and returns well above the company's FY22-FY26 record ({{ f.rev_cagr_fy22_26 }} revenue CAGR).</p>
</section>

<section class="page">
 <h2>8. Risks and what to monitor</h2>
 <div class="grid2e"><div><h3>Risks to our view (upside)</h3><ul>{% for x in risks_upside %}<li>{{ x }}</li>{% endfor %}</ul></div>
 <div><h3>Downside risks for the business</h3><ul>{% for x in risks_downside %}<li>{{ x }}</li>{% endfor %}</ul></div></div>
 <h3>What to monitor</h3><ul>{% for x in monitorables %}<li>{{ x }}</li>{% endfor %}</ul>
 <h2 style="margin-top:12px">9. Appendix: financial statements (₹ crore)</h2>
 {% for title, rows in [("Balance sheet summary", st.balance), ("Cash flow summary", st.cash)] %}<h3>{{ title }}</h3>
 <table><thead><tr><th></th>{% for c2 in st.cols %}<th class="{{ 'e' if loop.index0 >= st.n_hist else '' }}">{{ c2 }}</th>{% endfor %}</tr></thead>
 {% for r in rows %}<tr class="{{ 'b' if r.bold else '' }}"><td>{{ r.label }}</td>{% for v in r.vals %}<td class="{{ 'e' if loop.index0 >= st.n_hist else '' }}">{{ v }}</td>{% endfor %}</tr>{% endfor %}</table>{% endfor %}
 <p class="src">Standardised from audited consolidated statements; every historical figure is traced to the filing page in the model's Reported sheet and tied to the reported totals.</p>
</section>

<section class="page">
 <h2>10. Methodology, sources and disclaimer</h2>
 <h3>Methodology</h3>
 <p>Historical statements are transcribed line by line from the audited consolidated statements and mapped to a standard schema. Every reported total ({{ tieout_labels }}) is reproduced to the paisa, and cash reconciles to the cash flow statement every year. The forecast is a fully integrated three-statement model with no balancing plug: cash comes from the cash flow statement. Valuation is a three-stage FCFF DCF cross-checked against {% if val.comps %}peer multiples, {% endif %}scenarios, sensitivities and a reverse DCF. {{ c.audit_note }} The workbook recalculates to the same values as the Python engine.</p>
 <h3>Sources</h3><ul>{% for s in c.sources %}<li>{{ s }}</li>{% endfor %}</ul>
 <p class="small">{{ market_source }} {{ shareholding_source }}</p>
 <h3>Disclaimer</h3><p class="disc">{{ c.disclaimer }}</p>
</section>
</body></html>"""

ONEPAGER = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{{ c.title }} - one-page summary</title><style>{{ css|safe }}
body { font-size: 8.6pt; } h3 { margin: 6px 0 2px; } .thesis p { margin-bottom: 4px; }</style></head><body>
<section>
 <div class="top">
  <div><div class="kicker">Equity research summary, {{ report_date }}<br>{{ c.sector }}</div><h1>{{ c.title }}</h1><div class="sub">{{ c.subtitle }}</div>
   <div class="small" style="margin-top:3px">{% if author %}Prepared by {{ author }} using {{ platform }}{% else %}Prepared with {{ platform }}{% endif %}. NSE: {{ c.nse }}</div></div>
  <div class="rating"><div class="kicker">Rating</div><div class="r">{{ f.rating|capitalize }}</div>
   <table class="kv" style="width:auto"><tr><td>Price</td><td>{{ f.price }}</td></tr><tr><td>Fair value (DCF)</td><td><b>{{ f.target }}</b></td></tr><tr><td>Upside / (downside)</td><td>{{ f.upside }}</td></tr></table></div>
 </div>
 <p class="headline">{{ headline }}</p>
 <div class="grid2">
  <div class="thesis">{% for t in thesis %}<h3>{{ t.title }}</h3><p>{{ t.text }}</p>{% endfor %}
   <h3>Key risks to the call</h3><ul>{% for x in risks_upside[:3] %}<li>{{ x }}</li>{% endfor %}</ul></div>
  <div>
   <div class="cap">Key financials (₹ crore)</div>
   <table><thead><tr><th></th>{% for y in kf.years %}<th class="{{ 'e' if 'E' in y else '' }}">{{ y }}</th>{% endfor %}</tr></thead>
   {% for lab, vals in kf.rows %}<tr><td>{{ lab }}</td>{% for v in vals %}<td class="{{ 'e' if 'E' in kf.years[loop.index0] else '' }}">{{ v }}</td>{% endfor %}</tr>{% endfor %}</table>
   <div class="cap" style="margin-top:6px">Valuation</div>
   <table class="kv"><tr><td>DCF base / weighted</td><td>{{ f.target }} / {{ f.weighted }}</td></tr><tr><td>DCF bull / bear</td><td>{{ f.bull }} / {{ f.bear }}</td></tr>
   {% if val.comps %}<tr><td>Peers: EV/EBITDA / P/E median</td><td>{{ val.comps.implied[0][2] }} / {{ val.comps.implied[1][2] }}</td></tr>{% endif %}
   <tr><td>WACC / terminal growth</td><td>{{ f.wacc }} / {{ f.g }}</td></tr><tr><td>Price implies</td><td>WACC {{ f.implied_wacc }} or ~{{ f.implied_cagr }} growth for 10 years</td></tr></table>
   <div class="cap" style="margin-top:6px">Valuation range (₹ per share)</div><div class="chart">{{ ch.football|safe }}</div>
   <div class="src">Diamond = central value; black line = price. {{ c.peer_range_note }}</div>
  </div>
 </div>
 <p class="disc">{{ c.disclaimer }} Sources: {{ c.onepager_sources }} Full report and model: CompThesis.</p>
</section></body></html>"""


def render_html(d: ReportData) -> Dict[str, str]:
    env = Environment(autoescape=True)
    ctx = build_context(d)
    ctx["css"] = CSS
    return {"full": env.from_string(FULL).render(**ctx), "onepager": env.from_string(ONEPAGER).render(**ctx)}


def typeset(html: str) -> str:
    """Proper apostrophes in the running text (the templates and content files use straight ones)."""
    return re.sub(r"(?<=[A-Za-z])(?:'|&#39;)(?=(?:s|t|re|ll|ve)\b)|(?<=[a-z]s)(?:'|&#39;)(?= [a-z])", "\u2019", html)


def to_pdf(html: str, pdf_path: str, footer_left: str) -> None:
    from playwright.sync_api import sync_playwright
    footer = (f'<div style="font-family:Source Sans 3,sans-serif;font-size:7px;color:#5d6c64;width:100%;padding:0 13mm;'
              f'display:flex;justify-content:space-between"><span>{footer_left}</span>'
              f'<span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>')
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page()
        pg.set_content(typeset(html), wait_until="load")
        pg.pdf(path=pdf_path, format="A4", print_background=True, display_header_footer=True,
               header_template="<div></div>", footer_template=footer, prefer_css_page_size=True)
        b.close()


def cover_png(pdf_path: str, width: int = 840) -> Optional[str]:
    """First page of the report as an image (shown on the web app's home page). Needs poppler; skipped without it."""
    import shutil
    import subprocess
    if shutil.which("pdftoppm") is None:
        return None
    stem = pdf_path.replace("_Research_Report.pdf", "_Cover")
    subprocess.run(["pdftoppm", "-png", "-singlefile", "-f", "1", "-l", "1", "-scale-to-x", str(width), "-scale-to-y", "-1",
                    pdf_path, stem], check=True)
    return stem + ".png"


def build(project_path: str, out_dir: str) -> Dict[str, str]:
    d = ReportData(project_path)
    html = render_html(d)
    os.makedirs(out_dir, exist_ok=True)
    stem = (d.p.ticker or "company").replace(" ", "_")
    paths = {}
    foot = f"{d.p.company}. {d.cfg.get('platform', 'CompThesis')}. Educational use only, not investment advice"
    for kind, h in html.items():
        hp = os.path.join(out_dir, f"{stem}_{'Research_Report' if kind == 'full' else 'One_Pager'}.html")
        open(hp, "w", encoding="utf-8").write(h)
        pp = hp[:-5] + ".pdf"
        to_pdf(h, pp, foot)
        paths[kind] = pp
    cover_png(paths["full"])
    return paths
