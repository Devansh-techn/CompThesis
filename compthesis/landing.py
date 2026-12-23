"""Figures for the public landing page: one company followed from its filing to its value.

Everything here is read from the published workspace or run through the same engine, so the story on the landing page
can never disagree with the model behind the sign-in.
"""
from __future__ import annotations

from typing import Dict, List

from .forecast import forecast
from .valuation import Scenario, apply_scenario, run_dcf

GROWTH = [round(-0.06 + 0.01 * i, 4) for i in range(17)]      # points added to growth in every forecast year
CAPITAL = [round(-0.05 + 0.005 * i, 4) for i in range(17)]    # points added to the cost of capital
READER = {"matched": 1047, "total": 1048}                     # docs/EXTRACTION_VALIDATION.md; a test keeps the two in step


def _grid(p) -> List[List[float]]:
    """Value per share for each cost of capital (rows) and growth (columns)."""
    fins = [forecast(p.hist, apply_scenario(p.drivers, Scenario("field", g, 0.0, 0.0, 0.0, 1.0))) for g in GROWTH]
    return [[round(run_dcf(f, p.valuation, w).value_per_share, 1) for f in fins] for w in CAPITAL]


def story(w: Dict, p) -> Dict:
    """The six steps for one industrial company."""
    pl = next(t for t in w["reported"] if t["title"] == "Profit and loss")
    rev = next(c for c in w["charts"] if c["title"] == "Revenue")
    line = {x["label"]: x["v"] for x in w["bridge"]}
    checks = [c for c in w["checks"] if c["group"] == "Against the filings"]
    return {
        "id": w["id"], "name": w["content"]["short_name"], "price": w["result"]["price"], "value": w["result"]["value"],
        "price_date": w["market"]["prices"][-1]["date"], "years": w["years"], "n_hist": w["n_hist"],
        "sheet": {"title": pl["title"], "cols": pl["cols"], "rows": [{"label": r["label"], "vals": r["vals"], "total": r.get("s") == "total"} for r in pl["rows"]],
                  "source": pl["sources"][-1]["text"]},
        "figures": sum(1 for t in w["reported"] for r in t["rows"] for v in r["vals"] if v is not None),
        "totals": len(checks), "revenue": rev["vals"],
        "flows": {"years": w["flows"]["years"], "vals": w["flows"]["vals"], "pv": w["flows"]["pv"], "n_solid": w["flows"]["n_solid"]},
        "explicit": next(v for k, v in line.items() if k.startswith("Cash flows")), "fade": line["Fade years"], "terminal": line["Everything after"], "enterprise": line["Enterprise value"], "equity": line["Equity value"], "coc": w["coc"][-1]["v"],
        "field": {"growth": GROWTH, "capital": CAPITAL, "values": _grid(p)},
    }
