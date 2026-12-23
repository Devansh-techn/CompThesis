"""Benchmark the extractor against hand-transcribed reported.json files.

For each source PDF, both years it presents are compared with the hand-entered values for every key the two have in
common (with a few aliases where the hand-built file splits a line, e.g. revenue by product/service). A value counts
as correct when it matches to within ₹0.01 crore.
"""
from __future__ import annotations

import json
import os
import re
from typing import Dict, List

from .extract import extract

ALIASES = {
    ("profit_and_loss", "rev_ops"): ["rev_products", "rev_services", "other_operating_revenue"],
    ("cash_flow", "capex_payments"): ["purchase_ppe_intangibles"],
    ("cash_flow", "lt_borrowing_net"): ["lt_borrowing_proceeds", "lt_borrowing_repayment"],
}


def hand_value(rec: Dict, section: str, key: str):
    sec = rec.get(section, {})
    if key in sec:
        return sec[key]
    parts = ALIASES.get((section, key))
    if parts and all(p in sec for p in parts):
        return round(sum(sec[p] for p in parts), 2)
    return None


def compare(pdf: str, reported: Dict) -> Dict:
    ex = extract(pdf)
    rows, missing = [], []
    for year, attr in ((ex.years[0], "current"), (ex.years[1], "prior")):
        rec = reported["years"].get(str(year))
        if not rec:
            continue
        for section, items in ex.items.items():
            for key, it in items.items():
                hv = hand_value(rec, section, key)
                if hv is None:
                    continue
                got = round(getattr(it, attr), 2)
                rows.append({"year": year, "section": section, "key": key, "extracted": got, "hand": hv,
                             "ok": abs(got - hv) <= 0.011, "page": it.page, "label": it.label})
            for key in rec.get(section, {}):
                if key not in items and not any(key in v for (s, _), v in ALIASES.items() if s == section):
                    missing.append((year, section, key))
    return {"pdf": os.path.basename(pdf), "years": ex.years, "rows": rows, "missing": missing,
            "checks_ok": all(ok for _, ok, _ in ex.checks), "checks": ex.checks}


def benchmark(company_dirs: List[str]) -> List[Dict]:
    out = []
    for d in company_dirs:
        rep = json.load(open(os.path.join(d, "reported.json"), encoding="utf-8"))
        src = os.path.join(d, "sources")
        for f in sorted(os.listdir(src)):
            if re.search(r"Consolidated_Financial_Statements\.pdf$", f):
                out.append(compare(os.path.join(src, f), rep))
    return out


def summary(results: List[Dict]) -> str:
    lines, tot, ok = [], 0, 0
    for r in results:
        n, k = len(r["rows"]), sum(x["ok"] for x in r["rows"])
        tot, ok = tot + n, ok + k
        lines.append(f"{r['pdf']}: FY{r['years'][0]}/FY{r['years'][1]}  {k}/{n} values match"
                     f"  internal checks {'PASS' if r['checks_ok'] else 'FAIL'}  not extracted: {len(r['missing'])}")
        for x in r["rows"]:
            if not x["ok"]:
                lines.append(f"    MISMATCH FY{x['year']} {x['section']}.{x['key']}: extracted {x['extracted']} vs hand {x['hand']}"
                             f"  ({x['page']}: {x['label'][:60]})")
        for lab, good, det in r["checks"]:
            if not good:
                lines.append(f"    CHECK FAIL {lab}: {det}")
    lines.append(f"TOTAL {ok}/{tot} = {ok / tot:.1%}" if tot else "no comparisons")
    return "\n".join(lines)
