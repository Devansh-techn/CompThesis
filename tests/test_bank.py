"""Bank engine: data integrity, hand-checked residual income maths, and HDFC Bank run."""
import os

import pytest

from compthesis.bank import BankDataError, implied_long_run_roe, load_bank, value_bank

ROOT = os.path.join(os.path.dirname(__file__), "..")
P = os.path.join(ROOT, "data", "hdfc_bank", "project.json")


def test_history_ties_and_ratios():
    raw, h, d, vi = load_bank(P)
    der = h.derived()
    assert h.years == [2024, 2025, 2026]
    assert abs(der["pat"][-1] - 74671.29) < 0.01
    assert abs(der["nim"][-1] - 0.0329) < 0.0005          # NII / average interest-earning assets
    assert abs(der["roe"][-1] - 0.1403) < 0.0005


def test_residual_income_identity():
    """With ROE = Ke forever and no subsidiaries, value = book value (residual income is zero)."""
    raw, h, d, vi = load_bank(P)
    vi.subsidiaries, vi.cost_of_investment_in_subsidiaries = [], 0.0
    vi.roll_forward_years, vi.dividends_since_valuation_date = 0.0, 0.0
    r0 = value_bank(h, d, vi)
    # explicit years earn above Ke here, so value > book; a long-run ROE equal to Ke gives justified P/B of 1
    r1 = value_bank(h, d, vi, roe_lr=vi.ke)
    assert abs(r1.justified_pb_lr - 1.0) < 1e-12
    assert r1.value_per_share < r0.value_per_share
    assert abs(r1.bank_equity_value - (r1.bv0 + r1.pv_ri)) < 1e-6


def test_hdfc_value_and_implied_roe_consistent():
    raw, h, d, vi = load_bank(P)
    r = value_bank(h, d, vi)
    roe = implied_long_run_roe(h, d, vi)
    assert roe is not None and roe > vi.long_run_roe
    assert abs(value_bank(h, d, vi, roe_lr=roe).value_per_share - vi.price) < 0.5
    assert r.rating in ("BUY", "HOLD", "SELL")


def test_ke_must_exceed_g():
    raw, h, d, vi = load_bank(P)
    with pytest.raises(BankDataError):
        value_bank(h, d, vi, ke_delta=-0.10)
