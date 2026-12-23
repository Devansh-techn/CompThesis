"""Equity research report and one-pager for banks (residual-income engine).

Same rules as compthesis.report: every number in the text, tables and charts comes from one model run, and
company text in report_content.json uses {{placeholders}}; an unknown placeholder raises KeyError.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
from typing import Dict

from jinja2 import Environment

from . import report_charts as ch
from .bank import implied_long_run_roe, load_bank, sensitivity, value_bank
from .bank_peers import load_peers, metrics
from .report import CSS, to_pdf


def _p(x, d=1):
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


def _n(x, d=0):
    return "n/a" if x is None else (f"({abs(x):,.{d}f})" if x < 0 else f"{x:,.{d}f}")


def _inr(x, d=0):
    return f"₹{x:,.{d}f}"


class BankReportData:
    def __init__(self, project_path: str):
        self.raw, self.h, self.d, self.vi = load_bank(project_path)
        self.base = os.path.dirname(os.path.abspath(project_path))
        self.r = value_bank(self.h, self.d, self.vi)
        self.sens = sensitivity(self.h, self.d, self.vi)
        self.imp = implied_long_run_roe(self.h, self.d, self.vi)
        self.der = self.h.derived()
        self.content = json.load(open(os.path.join(self.base, "report_content.json"), encoding="utf-8"))
        self.cfg = self.raw.get("report", {})
        self.meta = json.load(open(os.path.join(self.base, "market", "market_meta.json"), encoding="utf-8"))
        rows = list(csv.DictReader(open(os.path.join(self.base, "market", "prices_daily.csv"), encoding="utf-8")))
        self.prices = [(dt.date.fromisoformat(x["date"]), float(x["close"]),
                        float(x["nifty50_close"]) if x.get("nifty50_close") else None) for x in rows]
        self.hy, self.fy = self.h.years, self.r.years
        pr = load_peers(self.base)
        self.peers = metrics(pr, self.vi.risk_free_rate, self.vi.equity_risk_premium, self.vi.terminal_growth) if pr else None
        self.peers_raw = pr
        self.facts = self._facts()

    # history + forecast series on one axis
    def s(self, hist_key, fc_key=None):
        return list(self.der[hist_key]) + list(self.r.rows[fc_key or hist_key])

    def ret(self, days):
        last = self.prices[-1]
        tgt = last[0] - dt.timedelta(days=days)
        past = [x for x in self.prices if x[0] <= tgt]
        if not past:
            return None, None
        p = past[-1]
        return last[1] / p[1] - 1, (last[2] / p[2] - 1) if (last[2] and p[2]) else None

    def _facts(self) -> Dict[str, str]:
        r, b, der, vi = self.r, self.h.bs, self.der, self.vi
        i = {y: k for k, y in enumerate(self.hy)}
        j = {y: k for k, y in enumerate(self.fy)}
        sg = self.sens["grid"]
        f = {
            "price": _inr(r.price, 2), "target": _inr(r.value_per_share), "upside": f"{r.upside * 100:+.1f}%",
            "rating": r.rating, "ke": _p(r.ke, 2), "g": _p(vi.terminal_growth), "roe_lr": _p(vi.long_run_roe),
            "implied_roe": _p(self.imp), "pb_price": f"{r.pb_implied_by_price:.2f}x", "pb_justified": f"{r.justified_pb_lr:.2f}x",
            "price_date": self.prices[-1][0].strftime("%d %b %Y"), "beta": f"{vi.beta:.2f}", "rf": _p(vi.risk_free_rate, 2),
            "erp": _p(vi.equity_risk_premium, 2), "subs_ps": _inr(r.subsidiaries_value / vi.shares),
            "bank_ps": _inr(r.value_per_share - r.subsidiaries_value / vi.shares),
            "sens_ke_down1": _inr(sg[2][0]), "sens_ke_up1": _inr(sg[2][4]), "sens_roe_up3": _inr(sg[4][2]), "sens_roe_down3": _inr(sg[0][2]),
            "sens_min": _inr(min(min(x) for x in sg)), "sens_max": _inr(max(max(x) for x in sg)),
            "holdco": _p(vi.holdco_discount, 0),
        }
        lo, hi = vi.terminal_growth - r.ke + 0.002, 0.0
        fk = lambda x: value_bank(self.h, self.d, vi, ke_delta=x).value_per_share - r.price
        if fk(lo) > 0 > fk(hi):
            for _ in range(60):
                m = (lo + hi) / 2
                lo, hi = (m, hi) if fk(m) > 0 else (lo, m)
            f["implied_ke"] = _p(r.ke + (lo + hi) / 2, 1)
        else:
            f["implied_ke"] = "n/a"
        bv, pats, divs = r.bv0, r.rows["pat"], r.rows["dividends"]
        for t in range(len(pats) - 1):
            bv = bv + pats[t] - divs[t]
        f["roe_fy31_ex"] = _p(pats[-1] / ((bv + bv + pats[-1] - divs[-1]) / 2), 1)
        for dg, key in ((0.01, "g_up1"), (-0.01, "g_down1")):
            f[key] = _inr(value_bank(self.h, self.d, vi, g_delta=dg).value_per_share)
        f["tp_share"] = _p(r.pv_terminal_premium / r.bank_equity_value, 0)
        if self.peers:
            pm, sj, im = self.peers["median"], self.peers["subject"], self.peers["implied"]
            oth = self.peers["others"]
            f.update({"peer_pb_med": f"{pm['pb']:.2f}x", "peer_pe_med": f"{pm['pe']:.1f}x", "peer_roe_med": _p(pm["roe"]),
                      "subj_pb": f"{sj['pb']:.2f}x", "subj_pe": f"{sj['pe']:.1f}x", "subj_roe": _p(sj["roe"]),
                      "peer_val_pb": _inr(im["pb"]["mid"]), "peer_val_pe": _inr(im["pe"]["mid"]), "peer_val_fit": _inr(im["pb_roe_fit"]["value"]),
                      "peer_pb_fit": f"{im['pb_roe_fit']['pb']:.2f}x",
                      "beta_rerun": f"{sj['beta']:.2f}", "beta_peer_med": f"{pm['beta']:.2f}",
                      "beta_peer_lo": f"{min(o['beta'] for o in oth):.2f}", "beta_peer_hi": f"{max(o['beta'] for o in oth):.2f}",
                      "ke_rerun": _p(sj["ke_capm"], 2), "ke_peer_med": _p(pm["ke_capm"], 2),
                      "ke_capm_lo": _p(min(o["ke_capm"] for o in oth), 1), "ke_capm_hi": _p(max(o["ke_capm"] for o in oth), 1),
                      "ke_impl_subj": _p(sj["ke_implied"], 1), "ke_impl_lo": _p(min(o["ke_implied"] for o in oth), 1),
                      "ke_impl_hi": _p(max(o["ke_implied"] for o in oth), 1),
                      "peer_up_pb": f"{im['pb']['mid'] / r.price - 1:+.0%}"})
        cells = [v for row in sg for v in row]
        above = [v for v in cells if v >= r.price]
        if not above:
            f["sens_note"] = f"All {len(cells)} cells are below today's {_inr(r.price, 2)}; the highest is {_inr(max(cells))}."
        else:
            f["sens_note"] = (f"{len(above)} of {len(cells)} cells reach today's {_inr(r.price, 2)} (highest {_inr(max(cells))}), and only "
                              f"with a cost of equity at least 1pp lower and a long-run ROE at least 3pp higher than our base case."
                              if len(above) == 1 and sg[4][0] >= r.price else
                              f"{len(above)} of {len(cells)} cells reach today's {_inr(r.price, 2)}; the highest is {_inr(max(cells))}.")
        for y in self.hy:
            k, t = i[y], f"fy{y % 100}"
            f.update({f"cd_{t}": _p(der["cd_ratio"][k]), f"borr_{t}": _p(der["borrowings_to_assets"][k]),
                      f"nim_{t}": _p(der["nim"][k], 2), f"ci_{t}": _p(der["cost_to_income"][k]), f"roe_{t}": _p(der["roe"][k]),
                      f"eta_{t}": _p(der["equity_to_assets"][k]), f"assets_{t}": f"₹{b['total'][k]:,.0f}",
                      f"adv_{t}": f"₹{b['advances'][k]:,.0f}", f"dep_{t}": f"₹{b['deposits'][k]:,.0f}",
                      f"pat_{t}": f"₹{der['pat'][k]:,.0f}"})
        for y in self.fy:
            k, t = j[y], f"fy{y % 100}"
            rr = r.rows
            f.update({f"nim_{t}": _p(rr["nim"][k], 2), f"ci_{t}": _p(self.d["cost_to_income"][k]), f"roe_{t}": _p(rr["roe"][k]),
                      f"pat_{t}": f"₹{rr['pat'][k]:,.0f}", f"cd_{t}": _p(rr["cd_ratio"][k]),
                      f"borr_{t}": _p(rr["borrowings_to_assets"][k])})
        pat = self.s("pat")
        f["pat_cagr_fc"] = _p((pat[-1] / pat[len(self.hy) - 1]) ** (1 / len(self.fy)) - 1)
        return f

    def fill(self, text: str) -> str:
        def rep(m):
            k = m.group(1).strip()
            if k not in self.facts:
                raise KeyError(f"Unknown placeholder {{{{{k}}}}} in report_content.json")
            return self.facts[k]
        return re.sub(r"\{\{([^}]+)\}\}", rep, text)


def _cols(d):
    return [f"FY{y % 100}A" for y in d.hy] + [f"FY{y % 100}E" for y in d.fy]


def tables(d: BankReportData) -> Dict:
    b, der, rr = d.h.bs, d.der, d.r.rows
    nH = len(d.hy)

    def money(label, hist, fc, bold=False):
        return {"label": label, "vals": [_n(x) for x in list(hist) + list(fc)], "bold": bold}

    def pct(label, hist, fc, dd=2):
        return {"label": label, "vals": [_p(x, dd) for x in list(hist) + list(fc)]}

    eq_h = der["equity"]
    pl = [money("Net interest income", der["nii"], rr["nii"]),
          money("Other income (core)", der["core_other_income"], rr["other_income"]),
          money("Operating expenses", der["opex"], rr["opex"]),
          money("Credit provisions", der["credit_provisions"], rr["credit_provisions"]),
          money("Profit before tax", der["pbt"], rr["pbt"]), money("Tax", der["tax"], rr["tax"]),
          money("Net profit", der["pat"], rr["pat"], True),
          {"label": "EPS (₹)", "vals": [f"{x / d.vi.shares:,.1f}" for x in d.s("pat")]}]
    bs = [money("Advances", b["advances"], rr["advances"]), money("Total assets", b["total"], rr["total_assets"], True),
          money("Deposits", b["deposits"], rr["deposits"]), money("Borrowings", b["borrowings"], rr["borrowings"]),
          money("Equity", eq_h, rr["equity"], True),
          {"label": "Book value per share (₹)", "vals": [f"{x / d.vi.shares:,.0f}" for x in list(eq_h) + list(rr["equity"])]}]
    ratios = [pct("Net interest margin (avg. IEA)", der["nim"], rr["nim"]),
              pct("Core other income / avg. assets", der["other_income_to_assets"], [d.d["other_income_to_assets"][t] for t in range(len(d.fy))]),
              pct("Cost-to-income (core)", der["cost_to_income"], d.d["cost_to_income"], 1),
              pct("Credit cost (avg. advances)", der["credit_cost"], d.d["credit_cost"]),
              pct("ROA", der["roa"], rr["roa"]), pct("ROE", der["roe"], rr["roe"], 1),
              pct("Advances growth", der["advances_growth"], d.d["advances_growth"], 1),
              pct("Deposits growth", der["deposits_growth"], d.d["deposits_growth"], 1),
              pct("Credit-deposit ratio", der["cd_ratio"], rr["cd_ratio"], 1),
              pct("Borrowings / assets", der["borrowings_to_assets"], rr["borrowings_to_assets"], 1),
              pct("Equity / assets", der["equity_to_assets"], rr["equity_to_assets"], 1)]
    kf_years = [f"FY{y % 100}A" for y in d.hy[-2:]] + [f"FY{y % 100}E" for y in d.fy[:2]]
    sl = slice(nH - 2, nH + 2)
    kf = {"years": kf_years, "rows": [
        ("Net interest income", [_n(x) for x in d.s("nii")[sl]]), ("Net profit", [_n(x) for x in d.s("pat")[sl]]),
        ("EPS (₹)", [f"{x / d.vi.shares:,.1f}" for x in d.s("pat")[sl]]),
        ("Book value / share (₹)", [f"{x / d.vi.shares:,.0f}" for x in (list(eq_h) + list(d.r.rows["equity"]))[sl]]),
        ("ROE", [_p(x) for x in (list(der["roe"]) + list(rr["roe"]))[sl]]),
        ("P/E (x)", [f"{d.r.price / (x / d.vi.shares):.1f}" for x in d.s("pat")[sl]]),
        ("P/B (x)", [f"{d.r.price / (x / d.vi.shares):.2f}" for x in (list(eq_h) + list(d.r.rows["equity"]))[sl]])]}
    ri = [{"y": f"FY{y % 100}E", "pat": _n(rr["pat"][t]), "ri": _n(rr["residual_income"][t])} for t, y in enumerate(d.fy)]
    r, vi = d.r, d.vi
    val = [("Book value, March 2026 (ex subsidiaries at cost)", _n(r.bv0)), ("PV of residual income, FY27-FY31", _n(r.pv_ri)),
           ("PV of terminal premium", _n(r.pv_terminal_premium)), ("Standalone bank equity value", _n(r.bank_equity_value)),
           ("Subsidiaries at market / book, after discount", _n(r.subsidiaries_value)), ("Equity value (31 March 2026)", _n(r.equity_value)),
           ("Per share at 31 March 2026 (₹)", f"{r.value_per_share_fye:,.0f}"),
           ("Per share at price date, bank rolled forward (₹)", f"{r.value_per_share:,.0f}")]
    ke = [("Riskless rate (G-sec less default spread)", _p(vi.risk_free_rate, 2)), ("Beta", f"{vi.beta:.2f}"),
          ("Equity risk premium", _p(vi.equity_risk_premium, 2)), ("Cost of equity", _p(r.ke, 2)),
          ("Terminal growth", _p(vi.terminal_growth)), ("Long-run ROE", _p(vi.long_run_roe)),
          ("Justified P/B = (ROE - g) / (Ke - g)", f"{r.justified_pb_lr:.2f}x")]
    subs = [{"name": s["name"], "stake": _p(s["stake"]), "attr": _n(s["attributable"]), "disc": _p(s["discount"], 0),
             "val": _n(s["after_discount"]), "ps": f"{s['after_discount'] / vi.shares:,.0f}",
             "basis": "Market value" if s.get("listed", True) else "Book value"} for s in r.subsidiaries_detail]
    sens = {"ke": [_p(x, 2) for x in d.sens["ke"]], "roe": [_p(x, 1) for x in d.sens["roe_lr"]],
            "grid": [[f"{v:,.0f}" for v in row] for row in d.sens["grid"]]}
    return {"cols": _cols(d), "n_hist": nH, "pl": pl, "bs": bs, "ratios": ratios, "kf": kf, "ri": ri, "val": val, "ke": ke,
            "subs": subs, "sens": sens, "peers": _peer_rows(d)}


def _peer_rows(d):
    if not d.peers:
        return None
    rows = [{"name": x["name"], "subject": x["ticker"] == d.peers_raw["subject"], "mcap": _n(x["mcap"]), "pb": f"{x['pb']:.2f}",
             "pe": f"{x['pe']:.1f}", "roe": _p(x["roe"]), "gnpa": _p(x["gnpa"], 2), "beta": f"{x['beta']:.2f}",
             "ke": _p(x["ke_capm"], 1), "kei": _p(x["ke_implied"], 1)} for x in d.peers["rows"]]
    m = d.peers["median"]
    return {"rows": rows, "median": {"pb": f"{m['pb']:.2f}", "pe": f"{m['pe']:.1f}", "roe": _p(m["roe"]), "beta": f"{m['beta']:.2f}",
                                     "ke": _p(m["ke_capm"], 1), "kei": _p(m["ke_implied"], 1)}}


def charts(d: BankReportData) -> Dict[str, str]:
    out = {}
    last = d.prices[-1][0]
    yr = [x for x in d.prices if x[0] >= last - dt.timedelta(days=365) and x[2]]
    out["price"] = ch.price_vs_index([x[0] for x in yr], [x[1] for x in yr], [x[2] for x in yr], d.content["short_name"], "Nifty 50")
    sh = d.meta["shareholding"]
    out["shareholding"] = ch.hbar(["Domestic institutions", "Foreign institutions", "Public and others"],
                                  [sh["dii"], sh["fii"], sh["public"] + sh["others"]], w=3.3, h=1.1)
    yl = [f"FY{y % 100}" for y in d.hy + d.fy]
    nH = len(d.hy)
    out["pat"] = ch.bars_actual_forecast(yl, d.s("pat"), nH, "Net profit (₹ crore)")
    roe = [x for x in list(d.der["roe"]) + list(d.r.rows["roe"])]
    off = 1 if roe[0] is None else 0
    out["roe"] = ch.line_actual_forecast(yl[off:], roe[off:], nH - off, "ROE", fmt="{:.1f}")
    nim = list(d.der["nim"]) + list(d.r.rows["nim"])
    out["nim"] = ch.line_actual_forecast(yl[off:], nim[off:], nH - off, "NIM", fmt="{:.2f}")
    cd = list(d.der["cd_ratio"]) + list(d.r.rows["cd_ratio"])
    out["cd"] = ch.line_actual_forecast(yl, cd, nH, "Credit-deposit ratio", fmt="{:.0f}")
    sg = d.sens["grid"]
    r = d.r
    rows = [{"label": "52-week range", "low": d.meta["fifty_two_week_low"], "high": d.meta["fifty_two_week_high"], "color": "#d5dbe3"},
            *([{"label": "Peers: P/B (min-max)", "low": d.peers["implied"]["pb"]["low"], "high": d.peers["implied"]["pb"]["high"],
                 "mid": d.peers["implied"]["pb"]["mid"]},
                {"label": "Peers: P/E (min-max)", "low": d.peers["implied"]["pe"]["low"], "high": d.peers["implied"]["pe"]["high"],
                 "mid": d.peers["implied"]["pe"]["mid"]}] if d.peers else []),
            {"label": "Ke ±1pp", "low": sg[2][4], "high": sg[2][0], "mid": r.value_per_share, "color": "#257de0"},
            {"label": "Long-run ROE ±3pp", "low": sg[0][2], "high": sg[4][2], "mid": r.value_per_share, "color": "#257de0"},
            {"label": "Ke and ROE together", "low": min(min(x) for x in sg), "high": max(max(x) for x in sg),
             "mid": r.value_per_share, "color": "#9cc3ef", "mid_label": False}]
    out["football"] = ch.football_field(rows, r.price, w=4.4, h=2.6)
    out["football_cover"] = ch.football_field(rows, r.price, w=4.6, h=2.4)
    out["build"] = ch.ev_composition([("Book value", r.bv0), ("PV residual income", r.pv_ri),
                                      ("Terminal premium", r.pv_terminal_premium), ("Subsidiaries", r.subsidiaries_value)])
    return out


def build_context(d: BankReportData) -> Dict:
    c, fill, r, vi = d.content, d.fill, d.r, d.vi
    rets = [(lab,) + d.ret(days) for lab, days in (("1 year", 365), ("3 years", 3 * 365), ("5 years", 5 * 365))]
    return {
        "c": c, "f": d.facts, "author": d.cfg.get("author"), "platform": d.cfg.get("platform", "CompThesis"),
        "report_date": dt.date.fromisoformat(d.cfg["date"]).strftime("%d %B %Y") if d.cfg.get("date") else dt.date.today().strftime("%d %B %Y"),
        "headline": fill(c["headline"]), "thesis": [{"title": t["title"], "text": fill(t["text"])} for t in c["thesis"]],
        "company": [fill(x) for x in c["company"]], "industry": [fill(x) for x in c["industry"]],
        "recent": [fill(x) for x in c["recent"]], "risks_upside": [fill(x) for x in c["risks_upside"]],
        "risks_downside": [fill(x) for x in c["risks_downside"]], "monitorables": [fill(x) for x in c["monitorables"]],
        "stock": [("Sector", c["sector"]), ("NSE / BSE code", f"{c['nse']} / {c['bse']}"),
                  ("Price", f"{_inr(r.price, 2)} ({d.facts['price_date']})"), ("Market cap", f"₹{r.price * vi.shares:,.0f} cr"),
                  ("52-week low / high", f"₹{d.meta['fifty_two_week_low']:,.0f} / ₹{d.meta['fifty_two_week_high']:,.0f}"),
                  ("Shares", f"{vi.shares:,.1f} cr"), ("P/B on FY26 standalone book",
                                                         f"{r.price * vi.shares / d.der['equity'][-1]:.2f}x")],
        "returns": [(a, _p(b) if b is not None else "n/a", _p(x) if x is not None else "n/a") for a, b, x in rets],
        "t": tables(d), "ch": charts(d), "notes": d.raw.get("assumption_notes", {}), "vnotes": d.raw.get("valuation_notes", {}),
        "peer_basis": d.peers_raw["basis"] if d.peers_raw else "", "beta_method": d.peers_raw.get("beta_method", "") if d.peers_raw else "",
        "peer_sources": [f"{b['name']}: {b['source']}" for b in d.peers_raw["banks"]] if d.peers_raw else [],
        "warnings": r.warnings, "market_source": d.meta["source"], "shareholding_source": d.meta["shareholding"]["source"],
    }


FULL = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{{ c.title }} - equity research</title><style>{{ css|safe }}</style></head><body>
<section class="page">
 <div class="top">
  <div><div class="kicker">Equity research · {{ c.sector }} · {{ report_date }}</div><h1>{{ c.title }}</h1><div class="sub">{{ c.subtitle }}</div>
   <div class="small" style="margin-top:4px">{% if author %}Prepared by {{ author }} using {{ platform }}{% else %}Prepared with {{ platform }}{% endif %}</div></div>
  <div class="rating"><div class="kicker">Rating</div><div class="r">{{ f.rating }}</div>
   <table class="kv" style="width:auto"><tr><td>Price</td><td>{{ f.price }}</td></tr><tr><td>Fair value (residual income)</td><td><b>{{ f.target }}</b></td></tr>
   <tr><td>Upside / (downside)</td><td>{{ f.upside }}</td></tr><tr><td>Price implies long-run ROE</td><td>{{ f.implied_roe }}</td></tr></table></div>
 </div>
 <div class="grid2">
  <div>
   <p class="headline">{{ headline }}</p>
   <div class="thesis">{% for x in thesis %}<h3>{{ x.title }}</h3><p>{{ x.text }}</p>{% endfor %}</div>
   <h3>Valuation range (₹ per share; diamond = base value, orange line = price)</h3>
   <div class="chart">{{ ch.football_cover|safe }}</div>
  </div>
  <div>
   <div class="box"><h3>Stock data</h3><table class="kv">{% for k, v in stock %}<tr><td>{{ k }}</td><td>{{ v }}</td></tr>{% endfor %}</table></div>
   <div class="cap">Share price vs Nifty 50, last 12 months</div><div class="chart">{{ ch.price|safe }}</div>
   <table><thead><tr><th>Absolute return</th><th>{{ c.short_name }}</th><th>Nifty 50</th></tr></thead>
   {% for a, b, x in returns %}<tr><td>{{ a }}</td><td>{{ b }}</td><td>{{ x }}</td></tr>{% endfor %}</table>
   <div class="cap">Shareholding, {{ c.shareholding_label }} (no promoter)</div><div class="chart">{{ ch.shareholding|safe }}</div>
   <div class="cap">Key financials (standalone, ₹ crore)</div>
   <table><thead><tr><th></th>{% for y in t.kf.years %}<th class="{{ 'e' if 'E' in y else '' }}">{{ y }}</th>{% endfor %}</tr></thead>
   {% for lab, vals in t.kf.rows %}<tr><td>{{ lab }}</td>{% for v in vals %}<td class="{{ 'e' if 'E' in t.kf.years[loop.index0] else '' }}">{{ v }}</td>{% endfor %}</tr>{% endfor %}</table>
   <div class="src">Source: company filings; CompThesis model (E = estimate). P/E and P/B at today's price on standalone figures, which include no subsidiary value. Market data: Yahoo Finance; shareholding: {{ c.shareholding_provider }}.</div>
  </div>
 </div>
</section>

<section class="page">
 <h2>1. Company overview</h2>
 <div class="grid2"><div>{% for p in company %}<p>{{ p }}</p>{% endfor %}</div>
 <div class="box"><h3>Facts</h3><table class="kv">{% for k, v in c.facts %}<tr><td>{{ k }}</td><td>{{ v }}</td></tr>{% endfor %}</table>
 <div class="src">{{ c.facts_source }}</div></div></div>
 <h2 style="margin-top:10px">2. Industry context</h2>
 {% for p in industry %}<p>{{ p }}</p>{% endfor %}<p class="src">{{ c.industry_source }}</p>
 <h2 style="margin-top:10px">3. {{ c.recent_title }}</h2>
 {% for p in recent %}<p>{{ p }}</p>{% endfor %}<p class="src">{{ c.recent_source }}</p>
 <div class="grid2e"><div><div class="cap">Credit-deposit ratio: merger peak to rebalancing</div><div class="chart">{{ ch.cd|safe }}</div></div>
 <div><div class="cap">Net interest margin on avg. interest-earning assets, %</div><div class="chart">{{ ch.nim|safe }}</div></div></div>
 <div class="src">Dark = actual (standalone), light/dashed = CompThesis forecast.</div>
</section>

<section class="page">
 <h2>4. Financial analysis and forecasts, FY24-FY31</h2>
 <p>History starts in FY24, the first full year after the merger; pre-merger years are not comparable. Other income is shown on a core basis: we take out the FY26 gain on selling HDB Financial shares in its IPO, the FY24 Credila sale gain and dividends from subsidiaries, because the subsidiaries are valued separately. Credit provisions include floating provisions.</p>
 <div class="grid2e"><div><div class="cap">Net profit, ₹ crore</div><div class="chart">{{ ch.pat|safe }}</div></div>
 <div><div class="cap">Return on equity, %</div><div class="chart">{{ ch.roe|safe }}</div></div></div>
 {% for title, rows in [("Profit and loss (₹ crore)", t.pl), ("Balance sheet (₹ crore)", t.bs), ("Key ratios", t.ratios)] %}<h3>{{ title }}</h3>
 <table><thead><tr><th></th>{% for c2 in t.cols %}<th class="{{ 'e' if loop.index0 >= t.n_hist else '' }}">{{ c2 }}</th>{% endfor %}</tr></thead>
 {% for r in rows %}<tr class="{{ 'b' if r.bold else '' }}"><td>{{ r.label }}</td>{% for v in r.vals %}<td class="{{ 'e' if loop.index0 >= t.n_hist else '' }}">{{ v }}</td>{% endfor %}</tr>{% endfor %}</table>{% endfor %}
 <p class="src">EPS on the FY26 diluted share count (post-bonus) for every year, so years are comparable; reported FY25 diluted EPS is ₹43.95. Borrowings are the balancing item in the forecast: deposits growing faster than loans pay down the legacy HDFC Ltd borrowings. Net profit grows at {{ f.pat_cagr_fc }} a year FY26-FY31 in our base case.</p>
</section>

<section class="page">
 <h2>5. Forecast assumptions and their basis</h2>
 <table><thead><tr><th>Driver</th><th class="l">Basis (full text in the model)</th></tr></thead>
 {% for k, lab in [("advances_growth","Advances growth"),("deposits_growth","Deposits growth"),("nim","Net interest margin"),("other_income_to_assets","Core other income"),("cost_to_income","Cost-to-income"),("credit_cost","Credit cost"),("tax_rate","Tax rate"),("payout","Dividend payout")] %}
 <tr><td>{{ lab }}</td><td class="l">{{ notes.get(k, '') }}</td></tr>{% endfor %}</table>
 <h2 style="margin-top:12px">6. Valuation</h2>
 <p>We value the standalone bank with a residual-income model: value is today's book value plus the present value of profits above the cost of equity. After FY31 the bank is assumed to earn a long-run ROE of {{ f.roe_lr }} and grow {{ f.g }} a year, which gives a justified price-to-book of {{ f.pb_justified }}. Banks are valued on equity, not free cash flow, because deposits and borrowings are their raw material rather than financing. The subsidiaries are added at market value ({{ f.holdco }} holding-company discount on the listed ones) or book value.</p>
 <div class="grid2e"><div><h3>Cost of equity and long-run assumptions</h3><table class="kv">{% for k, v in t.ke %}<tr><td>{{ k }}</td><td>{{ v }}</td></tr>{% endfor %}</table>
 <h3>Residual income (₹ crore)</h3><table><thead><tr><th></th>{% for x in t.ri %}<th class="e">{{ x.y }}</th>{% endfor %}</tr></thead>
 <tr><td>Net profit</td>{% for x in t.ri %}<td class="e">{{ x.pat }}</td>{% endfor %}</tr>
 <tr><td>Residual income</td>{% for x in t.ri %}<td class="e">{{ x.ri }}</td>{% endfor %}</tr></table></div>
 <div><h3>From book value to value per share (₹ crore)</h3><table class="kv">{% for k, v in t.val %}<tr class="{{ 'b' if 'equity value' in k|lower or 'price date' in k else '' }}"><td>{{ k }}</td><td>{{ v }}</td></tr>{% endfor %}</table></div></div>
</section>

<section class="page">
 <h3 style="margin-top:0">Subsidiaries (sum of the parts)</h3>
 <table><thead><tr><th>Company</th><th>Stake</th><th>Attributable (₹ cr)</th><th>Discount</th><th>Value used (₹ cr)</th><th>₹ / share</th><th>Basis</th></tr></thead>
 {% for s in t.subs %}<tr><td>{{ s.name }}</td><td>{{ s.stake }}</td><td>{{ s.attr }}</td><td>{{ s.disc }}</td><td>{{ s.val }}</td><td>{{ s.ps }}</td><td>{{ s.basis }}</td></tr>{% endfor %}</table>
 <p class="src">Listed subsidiaries at NSE closing market capitalisation on 22 Dec 2026 (HDFC AMC: 21 Dec 2026, as its 22 Dec close was missing from the price feed); unlisted at the bank's share of their book value. {{ vnotes.get('unlisted_subsidiaries', '') }} {{ vnotes.get('investment_in_subsidiaries_nim', '') }}</p>
 <div class="grid2e"><div><h3>Sensitivity: value per share (₹)</h3>
 <table class="sens"><thead><tr><th>ROE \ Ke</th>{% for x in t.sens.ke %}<th>{{ x }}</th>{% endfor %}</tr></thead>
 {% for row in t.sens.grid %}{% set ri = loop.index0 %}<tr><td>{{ t.sens.roe[ri] }}</td>{% for v in row %}<td class="{{ 'c' if ri == 2 and loop.index0 == 2 else '' }}">{{ v }}</td>{% endfor %}</tr>{% endfor %}</table>
 <p class="small">{{ f.sens_note }}</p></div>
 <div><h3>Valuation range</h3><div class="chart">{{ ch.football|safe }}</div></div></div>
 <h3>What the current price implies</h3>
 <p>After taking out the subsidiaries at market value, {{ f.price }} values the standalone bank at {{ f.pb_price }} its March 2026 book value. With a {{ f.ke }} cost of equity and {{ f.g }} growth, that needs a long-run ROE of {{ f.implied_roe }}, against {{ f.roe_fy26 }} in FY26 and {{ f.roe_fy31_ex }} in our FY31 forecast (on book value excluding subsidiaries). HDFC Bank earned 16-17% in the five years before the merger (FY19-FY23), so the price assumes returns above that record. Alternatively, at our 15% long-run ROE the price needs a cost of equity of {{ f.implied_ke }} instead of {{ f.ke }}: <b>the SELL depends on the cost of equity</b>, and anyone who sees HDFC Bank's cost of equity near {{ f.implied_ke }} would reach a different conclusion.</p>
 <p>Our 15% long-run ROE is an input, but it is consistent with the {{ f.roe_fy31_ex }} our driver-based forecast reaches in FY31. The terminal premium is {{ f.tp_share }} of the standalone bank's value, so the long-run assumptions matter more than the five-year forecast. Terminal growth of 6% instead of 5% gives {{ f.g_up1 }} a share; 4% gives {{ f.g_down1 }}.</p>
</section>

{% if t.peers %}<section class="page">
 <h2>7. Peer comparison and cost-of-equity cross-check</h2>
 <p>Against ICICI Bank, Kotak Mahindra Bank and Axis Bank on consolidated FY26 figures, HDFC Bank trades at {{ f.subj_pb }} book and {{ f.subj_pe }} earnings, below the peer medians of {{ f.peer_pb_med }} and {{ f.peer_pe_med }}, with a {{ f.subj_roe }} ROE against a peer median of {{ f.peer_roe_med }}. At peer-median multiples HDFC Bank would be worth {{ f.peer_val_pb }} (P/B) or {{ f.peer_val_pe }} (P/E) a share, and the peers' ROE-to-P/B line puts it at {{ f.peer_pb_fit }} book, {{ f.peer_val_fit }}. <b>On relative value HDFC Bank is not expensive; it is the second-cheapest of the four.</b> The SELL is an absolute call: the whole group is priced above what our cost of equity supports.</p>
 <table><thead><tr><th>Bank</th><th>Market cap (₹ cr)</th><th>P/B</th><th>P/E</th><th>ROE</th><th>Gross NPA</th><th>Beta</th><th>CAPM Ke</th><th>Ke implied by P/B</th></tr></thead>
 {% for x in t.peers.rows %}<tr class="{{ 'b' if x.subject else '' }}"><td>{{ x.name }}</td><td>{{ x.mcap }}</td><td>{{ x.pb }}x</td><td>{{ x.pe }}x</td><td>{{ x.roe }}</td><td>{{ x.gnpa }}</td><td>{{ x.beta }}</td><td>{{ x.ke }}</td><td>{{ x.kei }}</td></tr>{% endfor %}
 <tr class="b"><td>Peer median (ex HDFC Bank)</td><td></td><td>{{ t.peers.median.pb }}x</td><td>{{ t.peers.median.pe }}x</td><td>{{ t.peers.median.roe }}</td><td></td><td>{{ t.peers.median.beta }}</td><td>{{ t.peers.median.ke }}</td><td>{{ t.peers.median.kei }}</td></tr></table>
 <p class="src">{{ peer_basis }} ROE on average net worth. Gross NPA: HDFC Bank at Sep 2026, peers at Mar 2026. CAPM Ke = {{ f.rf }} + beta x {{ f.erp }}. "Ke implied by P/B" = g + (ROE - g) / (P/B) with g = {{ f.g }}: the cost of equity at which a bank earning today's ROE for ever is worth today's P/B. Consolidated P/B and P/E here include the subsidiaries, so they differ from the standalone multiples in section 6.</p>
 <h3>Is our cost of equity reasonable?</h3>
 <p>Our {{ f.ke }} uses a beta of {{ f.beta }}. Re-running the same regression to 22 December gives {{ f.beta_rerun }} ({{ f.ke_rerun }}), and the peers' betas run from {{ f.beta_peer_lo }} to {{ f.beta_peer_hi }} (median {{ f.beta_peer_med }}, {{ f.ke_peer_med }}). CAPM therefore places HDFC Bank's cost of equity between {{ f.ke_capm_lo }} and {{ f.ke_capm_hi }}, and our {{ f.ke }} sits in the middle. Market prices tell a different story: the P/B each bank trades at implies a cost of equity of {{ f.ke_impl_lo }} to {{ f.ke_impl_hi }} ({{ f.ke_impl_subj }} for HDFC Bank) if today's ROE persists. Either investors expect ROEs well above today's across the sector, or they accept returns below what CAPM asks. The {{ f.implied_ke }} implied for HDFC Bank by our full model (section 6) is above that range: it is measured on standalone book value excluding subsidiaries, with our five-year forecast and a 15% long-run ROE, rather than today's consolidated ROE held flat.</p>
 <p>So the evidence supports our cost of equity on CAPM, and the rating stays SELL under our rule, which is based on absolute value. A reader who prices banks the way the market currently does would see HDFC Bank as cheap against its peers ({{ f.peer_up_pb }} to the peer-median P/B value).</p>
{% else %}<section class="page">{% endif %}
 <h2 style="margin-top:12px">8. Risks and what to monitor</h2>
 <div class="grid2e"><div><h3>Risks to our view (upside)</h3><ul>{% for x in risks_upside %}<li>{{ x }}</li>{% endfor %}</ul></div>
 <div><h3>Downside risks for the business</h3><ul>{% for x in risks_downside %}<li>{{ x }}</li>{% endfor %}</ul></div></div>
 <h3>What to monitor</h3><ul>{% for x in monitorables %}<li>{{ x }}</li>{% endfor %}</ul>
 {% if warnings %}<p class="small">Model warnings: {{ warnings|join(' ') }}</p>{% endif %}
</section>

<section class="page">
 <h2>9. Methodology, sources and disclaimer</h2>
 <h3>Methodology</h3>
 <p>Standalone balance sheets and profit and loss accounts for FY24-FY26 are transcribed from the annual reports; assets and liabilities add to the reported totals and the profit and loss account to the reported net profit every year. The forecast grows advances and deposits, earns a margin on interest-earning assets, and builds equity from retained profit; borrowings balance the sheet. Value is residual income on book value (with the cost of investment in subsidiaries taken out), a terminal premium from the justified price-to-book, and the subsidiaries at market or book value. The bank part is rolled forward from 31 March 2026 to the price date at the cost of equity, less the dividend paid since. {{ c.audit_note }} The Excel workbook recalculates to the same value as the Python engine.</p>
 <h3>Sources</h3><ul>{% for s in c.sources %}<li>{{ s }}</li>{% endfor %}{% for s in peer_sources %}<li>{{ s }}</li>{% endfor %}</ul>
 <p class="small">Beta: {{ beta_method }}</p>
 <p class="small">{{ market_source }} {{ shareholding_source }}</p>
 <h3>Disclaimer</h3><p class="disc">{{ c.disclaimer }}</p>
</section>
</body></html>"""

ONEPAGER = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{{ c.title }} - one-page summary</title><style>{{ css|safe }}
body { font-size: 8.6pt; } h3 { margin: 6px 0 2px; } .thesis p { margin-bottom: 4px; }</style></head><body>
<section>
 <div class="top">
  <div><div class="kicker">Equity research summary · {{ c.sector }} · {{ report_date }}</div><h1>{{ c.title }}</h1><div class="sub">{{ c.subtitle }}</div>
   <div class="small" style="margin-top:3px">{% if author %}Prepared by {{ author }} using {{ platform }}{% else %}Prepared with {{ platform }}{% endif %} · NSE: {{ c.nse }}</div></div>
  <div class="rating"><div class="kicker">Rating</div><div class="r">{{ f.rating }}</div>
   <table class="kv" style="width:auto"><tr><td>Price</td><td>{{ f.price }}</td></tr><tr><td>Fair value</td><td><b>{{ f.target }}</b></td></tr><tr><td>Upside / (downside)</td><td>{{ f.upside }}</td></tr></table></div>
 </div>
 <p class="headline">{{ headline }}</p>
 <div class="grid2">
  <div class="thesis">{% for x in thesis %}<h3>{{ x.title }}</h3><p>{{ x.text }}</p>{% endfor %}
   <h3>Key risks to the call</h3><ul>{% for x in risks_upside[:3] %}<li>{{ x }}</li>{% endfor %}</ul></div>
  <div>
   <div class="cap">Key financials (standalone, ₹ crore)</div>
   <table><thead><tr><th></th>{% for y in t.kf.years %}<th class="{{ 'e' if 'E' in y else '' }}">{{ y }}</th>{% endfor %}</tr></thead>
   {% for lab, vals in t.kf.rows %}<tr><td>{{ lab }}</td>{% for v in vals %}<td class="{{ 'e' if 'E' in t.kf.years[loop.index0] else '' }}">{{ v }}</td>{% endfor %}</tr>{% endfor %}</table>
   <div class="cap" style="margin-top:6px">Valuation</div>
   <table class="kv"><tr><td>Standalone bank / subsidiaries (₹ per share)</td><td>{{ f.bank_ps }} / {{ f.subs_ps }}</td></tr>
   <tr><td>Cost of equity / growth / long-run ROE</td><td>{{ f.ke }} / {{ f.g }} / {{ f.roe_lr }}</td></tr>
   <tr><td>Justified P/B vs P/B at price</td><td>{{ f.pb_justified }} vs {{ f.pb_price }}</td></tr>
   <tr><td>Sensitivity range (Ke ±1pp, ROE ±3pp)</td><td>{{ f.sens_min }} to {{ f.sens_max }}</td></tr>
   <tr><td>Price implies</td><td>long-run ROE {{ f.implied_roe }}, or Ke {{ f.implied_ke }}</td></tr>
   {% if t.peers %}<tr><td>Peers: P/B / P/E median value</td><td>{{ f.peer_val_pb }} / {{ f.peer_val_pe }}</td></tr>
   <tr><td>P/B, P/E vs peer median (consol.)</td><td>{{ f.subj_pb }} vs {{ f.peer_pb_med }}, {{ f.subj_pe }} vs {{ f.peer_pe_med }}</td></tr>{% endif %}</table>
   <div class="cap" style="margin-top:6px">Valuation range (₹ per share)</div><div class="chart">{{ ch.football|safe }}</div>
   <div class="src">Diamond = base or peer-median value; orange line = price. Peer rows: consolidated FY26 multiples of ICICI, Kotak and Axis applied to HDFC Bank.</div>
  </div>
 </div>
 <p class="disc">{{ c.disclaimer }} Sources: {{ c.onepager_sources }} Full report and model: CompThesis.</p>
</section></body></html>"""


def render_html(d: BankReportData) -> Dict[str, str]:
    env = Environment(autoescape=True)
    ctx = build_context(d)
    ctx["css"] = CSS
    return {"full": env.from_string(FULL).render(**ctx), "onepager": env.from_string(ONEPAGER).render(**ctx)}


def build(project_path: str, out_dir: str) -> Dict[str, str]:
    d = BankReportData(project_path)
    html = render_html(d)
    os.makedirs(out_dir, exist_ok=True)
    stem = d.raw["company"]["ticker"]
    foot = f"{d.raw['company']['name']} · {d.cfg.get('platform', 'CompThesis')} · Educational use only, not investment advice"
    paths = {}
    for kind, h in html.items():
        hp = os.path.join(out_dir, f"{stem}_{'Research_Report' if kind == 'full' else 'One_Pager'}.html")
        open(hp, "w", encoding="utf-8").write(h)
        pp = hp[:-5] + ".pdf"
        to_pdf(h, pp, foot)
        paths[kind] = pp
    return paths
