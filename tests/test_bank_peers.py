"""Peer banks: stored betas reproduce from the price files; multiples and implied values are arithmetic on sourced inputs."""
import datetime as dt
import os

import pytest

from compthesis.bank_peers import load_peers, metrics, regress_beta

BASE = os.path.join(os.path.dirname(__file__), "..", "data", "hdfc_bank")


def test_betas_reproduce_from_price_files():
    p = load_peers(BASE)
    end = dt.date.fromisoformat(p["price_date"])
    for b in p["banks"]:
        beta = regress_beta(os.path.join(BASE, "market", "peers", f"{b['ticker']}.json"),
                            os.path.join(BASE, "market", "peers", "NSEI.json"), end)
        assert abs(beta - b["beta"]) < 0.0015, b["ticker"]


def test_peer_metrics():
    m = metrics(load_peers(BASE), 0.0542, 0.0708, 0.05)
    s = m["subject"]
    assert s["ticker"] == "HDFCBANK" and len(m["others"]) == 3
    assert s["pb"] == pytest.approx(s["mcap"] / s["nw"]) and s["pe"] == pytest.approx(s["mcap"] / s["pat"])
    # implied Ke reproduces the P/B in a steady-state Gordon model
    for r in m["rows"]:
        assert (r["roe"] - 0.05) / (r["ke_implied"] - 0.05) == pytest.approx(r["pb"])
    assert m["implied"]["pb"]["low"] <= m["implied"]["pb"]["mid"] <= m["implied"]["pb"]["high"]
    assert m["implied"]["pb"]["mid"] == pytest.approx(m["median"]["pb"] * s["nw"] / s["shares"])
