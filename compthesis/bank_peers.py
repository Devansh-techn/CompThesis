"""Peer banks: consolidated P/B, P/E and ROE, peer-implied values, and a cost-of-equity cross-check.

Inputs live in data/<bank>/peers.json (every figure sourced there). Betas are reproducible from the Yahoo Finance
price files in market/peers/ with :func:`regress_beta`.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import statistics as st
from typing import Dict, List, Optional


def load_peers(base_dir: str) -> Optional[Dict]:
    path = os.path.join(base_dir, "peers.json")
    if not os.path.exists(path):
        return None
    return json.load(open(path, encoding="utf-8"))


def _series(path: str) -> Dict[dt.date, float]:
    d = json.load(open(path, encoding="utf-8"))["chart"]["result"][0]
    q = d["indicators"]["quote"][0]["close"]
    return {dt.datetime.fromtimestamp(t + 19800, dt.timezone.utc).date(): c for t, c in zip(d["timestamp"], q) if c}


def regress_beta(stock_path: str, index_path: str, end: dt.date, years: int = 3) -> float:
    """Friday-close weekly returns vs the index over `years` to `end`, Blume-adjusted."""
    s, ix = _series(stock_path), _series(index_path)
    start = end - dt.timedelta(days=365 * years)
    fr = sorted(d for d in s if start <= d <= end and d.weekday() == 4 and d in ix)
    rs = [s[b] / s[a] - 1 for a, b in zip(fr, fr[1:])]
    ri = [ix[b] / ix[a] - 1 for a, b in zip(fr, fr[1:])]
    mr, mi = st.mean(rs), st.mean(ri)
    cov = sum((x - mr) * (y - mi) for x, y in zip(rs, ri)) / (len(rs) - 1)
    raw = cov / st.variance(ri)
    return 0.67 * raw + 0.33


def metrics(peers: Dict, rf: float, erp: float, g: float) -> Dict:
    rows = []
    for b in peers["banks"]:
        mcap = b["price"] * b["shares"]
        roe = b["pat"] / ((b["nw"] + b["nw_prev"]) / 2)
        pb, pe = mcap / b["nw"], mcap / b["pat"]
        rows.append({**b, "mcap": mcap, "pb": pb, "pe": pe, "roe": roe,
                     "bvps": b["nw"] / b["shares"], "eps": b["pat"] / b["shares"],
                     "ke_capm": rf + b["beta"] * erp,
                     # Ke at which a steady-state bank earning today's ROE forever is worth today's P/B
                     "ke_implied": g + (roe - g) / pb})
    subj = next(r for r in rows if r["ticker"] == peers["subject"])
    others = [r for r in rows if r["ticker"] != peers["subject"]]
    med = {k: st.median(r[k] for r in others) for k in ("pb", "pe", "roe", "beta", "ke_capm", "ke_implied")}
    implied = {
        "pb": {"mid": med["pb"] * subj["bvps"], "low": min(r["pb"] for r in others) * subj["bvps"],
               "high": max(r["pb"] for r in others) * subj["bvps"]},
        "pe": {"mid": med["pe"] * subj["eps"], "low": min(r["pe"] for r in others) * subj["eps"],
               "high": max(r["pe"] for r in others) * subj["eps"]},
    }
    # P/B the peers' ROE-P/B relationship assigns to the subject's ROE (straight line through the peers)
    xs, ys = [r["roe"] for r in others], [r["pb"] for r in others]
    mx, my = st.mean(xs), st.mean(ys)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    pb_fit = my + slope * (subj["roe"] - mx)
    implied["pb_roe_fit"] = {"pb": pb_fit, "value": pb_fit * subj["bvps"], "slope": slope}
    return {"rows": rows, "subject": subj, "others": others, "median": med, "implied": implied}
