"""Analyst flags and optional local-AI commentary.

1. ``flags(fin)`` is deterministic: it scans the historical statements for movements an analyst would ask about
   (growth swings, margin shifts, working-capital days, cash conversion, capex spikes, reliance on other income,
   exceptional items, tax-rate swings, leverage changes). Every flag carries the exact figures behind it.
2. ``ai_commentary(flags, ...)`` optionally asks a local model served by Ollama (free, runs on the user's machine) to
   turn the flags into a short paragraph. The model only words the findings; it never calculates. A guard rejects the
   text if it contains any number that is not in the flags, and the deterministic summary is used instead.

The AI step is off unless an Ollama host is reachable; nothing leaves the machine.
"""
from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional

from .ratios import hist_driver_series, ratios
from .schema import Financials


@dataclass
class Flag:
    year: int
    area: str
    severity: str          # "watch" or "notable"
    text: str              # plain-English finding with its numbers
    values: Dict[str, float]


def _pct(x: float, d: int = 1) -> str:
    return f"{x * 100:.{d}f}%"


def flags(fin: Financials) -> List[Flag]:
    """Unusual movements in the historical years (forecast years are never flagged)."""
    H = getattr(fin, "n_hist", len(fin.years))
    r, y = fin.r, fin.years
    rt, dr = ratios(fin), hist_driver_series(fin)
    out: List[Flag] = []
    for i in range(1, H):
        yr = y[i]
        g, g0 = dr["revenue_growth"][i], dr["revenue_growth"][i - 1]
        if g is not None and g0 is not None and abs(g - g0) >= 0.08:
            out.append(Flag(yr, "growth", "notable" if abs(g - g0) >= 0.12 else "watch",
                            f"FY{yr % 100} revenue growth {_pct(g)} vs {_pct(g0)} the year before.", {"growth": g, "prior": g0}))
        for key, name, th in (("gross_margin", "Gross margin", 0.02), ("ebitda_margin", "EBITDA margin", 0.015)):
            a, b = rt[key][i], rt[key][i - 1]
            if a is not None and b is not None and abs(a - b) >= th:
                bps = round((a - b) * 10000)
                out.append(Flag(yr, "margin", "notable" if abs(a - b) >= 2 * th else "watch",
                                f"FY{yr % 100} {name[0].lower() + name[1:] if name.startswith('Gross') else name} {'rose' if a > b else 'fell'} {abs(bps)} bps to {_pct(a)} (from {_pct(b)}).",
                                {key: a, "prior": b, "bps": bps}))
        for key, name in (("receivable_days", "Receivable days"), ("inventory_days", "Inventory days"), ("payable_days", "Payable days")):
            a, b = dr[key][i], dr[key][i - 1]
            if a is not None and b is not None and abs(a - b) >= 10:
                out.append(Flag(yr, "working capital", "watch",
                                f"FY{yr % 100} {name.lower()} moved from {b:.0f} to {a:.0f}.", {key: a, "prior": b}))
        if r["ebitda"][i] > 0:
            conv = r["cfo"][i] / r["ebitda"][i]
            if conv < 0.6 or conv > 1.1:
                out.append(Flag(yr, "cash conversion", "notable" if conv < 0.5 else "watch",
                                f"FY{yr % 100} operating cash flow was {_pct(conv, 0)} of EBITDA.", {"cfo_to_ebitda": conv}))
        c, c0 = dr["capex_pct"][i], dr["capex_pct"][i - 1]
        if c is not None and c0 is not None and c0 > 0 and c / c0 >= 1.5 and c >= 0.03:
            out.append(Flag(yr, "capex", "watch", f"FY{yr % 100} capex rose to {_pct(c)} of revenue from {_pct(c0)}.",
                            {"capex_pct": c, "prior": c0}))
        pbt = r["pbt"][i]
        if pbt > 0 and r["other_income"][i] / pbt >= 0.10:
            s = r["other_income"][i] / pbt
            out.append(Flag(yr, "earnings quality", "watch", f"FY{yr % 100} other income was {_pct(s, 0)} of profit before tax.",
                            {"other_income_share": s}))
        if pbt > 0 and abs(r["exceptional_items"][i]) / pbt >= 0.02:
            s = r["exceptional_items"][i] / pbt
            out.append(Flag(yr, "exceptional items", "watch",
                            f"FY{yr % 100} exceptional items were a {'charge' if s > 0 else 'gain'} of {_pct(abs(s))} of profit before tax.",
                            {"exceptional_share": s}))
        t, t0 = dr["tax_rate"][i], dr["tax_rate"][i - 1]
        if t is not None and t0 is not None and abs(t - t0) >= 0.03:
            out.append(Flag(yr, "tax", "watch", f"FY{yr % 100} effective tax rate {_pct(t)} vs {_pct(t0)}.", {"tax_rate": t, "prior": t0}))
        nd, nd0 = rt["net_debt_to_ebitda"][i], rt["net_debt_to_ebitda"][i - 1]
        if nd is not None and nd0 is not None and abs(nd - nd0) >= 0.5:
            out.append(Flag(yr, "leverage", "watch", f"FY{yr % 100} net debt to EBITDA {nd:.2f}x vs {nd0:.2f}x (negative = net cash).",
                            {"net_debt_to_ebitda": nd, "prior": nd0}))
    return out


def summary(fl: List[Flag], company: str = "") -> str:
    """Deterministic summary: the notable flags first, then a count of the rest."""
    if not fl:
        return f"No unusual movements were found in {company or 'the company'}'s historical statements."
    notable = [f for f in fl if f.severity == "notable"]
    lead = notable or fl[:3]
    text = " ".join(f.text for f in lead[:4])
    rest = len(fl) - len(lead[:4])
    return text + (f" {rest} smaller movement{'s' if rest != 1 else ''} to watch." if rest > 0 else "")


NUM = re.compile(r"-?\d+(?:[.,]\d+)*")


def _numbers(text: str) -> set:
    return {n.replace(",", "") for n in NUM.findall(text)}


def guard(text: str, fl: List[Flag]) -> List[str]:
    """Numbers in the AI text that do not appear in the flags (fiscal-year labels like FY24 are allowed)."""
    allowed = set()
    for f in fl:
        allowed |= _numbers(f.text)
        allowed.add(str(f.year)); allowed.add(str(f.year % 100))
    return sorted(n for n in _numbers(text) if n not in allowed and n not in {"0", "1", "2", "3", "4", "5"})


def ai_commentary(fl: List[Flag], company: str, model: str = "llama3.1", host: str = "http://127.0.0.1:11434",
                  timeout: float = 60.0) -> Dict:
    """Ask a local Ollama model to word the flags. Returns {'text', 'source', 'rejected_numbers'}.
    Falls back to the deterministic summary if Ollama is unreachable or the text fails the number guard."""
    fallback = {"text": summary(fl, company), "source": "rules", "rejected_numbers": []}
    if not fl:
        return fallback
    prompt = ("You are an equity research assistant. Write one paragraph of at most 90 words for an analyst, summarising "
              f"what stands out in {company}'s historical financials. Use ONLY these findings and their numbers; do not "
              "calculate, estimate or add any other figure; do not give investment advice.\n\nFindings:\n"
              + "\n".join(f"- {f.text}" for f in fl))
    body = json.dumps({"model": model, "prompt": prompt, "stream": False, "options": {"temperature": 0.2}}).encode()
    try:
        req = urllib.request.Request(f"{host}/api/generate", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = json.loads(resp.read().decode()).get("response", "").strip()
    except Exception as e:  # Ollama not running, model missing, timeout
        fallback["note"] = f"Local model unavailable ({type(e).__name__}); rule-based summary shown."
        return fallback
    bad = guard(text, fl)
    if bad or not text:
        fallback["rejected_numbers"] = bad
        fallback["note"] = "The model's text contained figures not in the findings, so it was discarded."
        return fallback
    return {"text": text, "source": f"ollama:{model}", "rejected_numbers": []}


def to_dict(fl: List[Flag]) -> List[Dict]:
    return [asdict(f) for f in fl]
