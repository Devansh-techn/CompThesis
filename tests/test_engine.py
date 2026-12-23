import copy, json, os
import pytest

from compthesis.schema import (DataError, Drivers, ValuationInputs, DRIVER_KEYS, build_historical,
                             load_project, validate)
from compthesis.forecast import default_drivers, forecast
from compthesis.ratios import ratios
from compthesis.valuation import (dcf_core, rating, run_dcf, run_scenarios, value_per_share, wacc,
                                Scenario, DEFAULT_SCENARIOS)

ROOT = os.path.dirname(os.path.dirname(__file__))
DEMO = os.path.join(ROOT, "examples", "demo_company.json")


@pytest.fixture
def proj():
    return load_project(DEMO)


# ---- hand-checkable valuation maths ----
def test_dcf_flat_perpetuity_equals_1000():
    pv, tv, pv_tv = dcf_core([100.0] * 5, 0.10, 0.0, False)
    assert tv == pytest.approx(1000.0)
    assert sum(pv) == pytest.approx(100 * (1 - 1.1 ** -5) / 0.10)
    assert sum(pv) + pv_tv == pytest.approx(1000.0)  # perpetuity of 100 at 10% is worth exactly 1000


def test_dcf_mid_year_is_half_year_shift():
    _, _, _ = dcf_core([100.0] * 5, 0.10, 0.0, True)
    pv, tv, pv_tv = dcf_core([100.0] * 5, 0.10, 0.0, True)
    assert sum(pv) + pv_tv == pytest.approx(1000.0 * 1.1 ** 0.5)


def test_wacc_hand_calc():
    vi = ValuationInputs(0.07, 1.0, 0.06, 0.10, 0.04, price=100.0, shares=10.0)
    w, ke, we, wd = wacc(vi, total_debt=500.0, tax_rate=0.30)
    assert ke == pytest.approx(0.13)
    assert we == pytest.approx(2 / 3) and wd == pytest.approx(1 / 3)
    assert w == pytest.approx(2 / 3 * 0.13 + 1 / 3 * 0.10 * 0.70)


def test_wacc_not_above_growth_raises():
    with pytest.raises(ValueError):
        dcf_core([100.0], 0.05, 0.05, False)
    assert value_per_share([100.0], 0.05, 0.06, False, 0, 1) is None


def test_rating_thresholds():
    assert rating(0.15) == "BUY" and rating(0.149) == "HOLD"
    assert rating(-0.10) == "SELL" and rating(-0.099) == "HOLD"


# ---- forecast mechanics ----
def test_one_year_forecast_hand_calc():
    items = {
        "revenue": [100.0, 100.0], "cogs": [50.0, 50.0], "sga": [20.0, 20.0], "depreciation": [10.0, 10.0],
        "other_income": [0.0, 0.0], "interest_expense": [0.0, 0.0], "tax_expense": [5.0, 5.0],
        "cash": [50.0, 50.0], "receivables": [0.0, 0.0], "inventory": [0.0, 0.0], "other_current_assets": [0.0, 0.0],
        "net_ppe": [100.0, 100.0], "other_noncurrent_assets": [0.0, 0.0],
        "payables": [0.0, 0.0], "other_current_liabilities": [0.0, 0.0], "short_term_debt": [0.0, 0.0],
        "long_term_debt": [0.0, 0.0], "other_noncurrent_liabilities": [0.0, 0.0], "equity": [150.0, 150.0],
        "cfo": [15.0, 15.0], "capex": [10.0, 10.0], "other_investing": [0.0, 0.0], "net_borrowings": [0.0, 0.0],
        "dividends_paid": [0.0, 0.0], "other_financing": [0.0, 0.0],
    }
    hist = build_historical([2024, 2025], items)
    d = Drivers({k: [0.0] for k in DRIVER_KEYS})
    d.values.update(revenue_growth=[0.10], cogs_pct=[0.50], sga_pct=[0.20], dep_rate=[0.10], capex_pct=[0.10],
                    tax_rate=[0.25], payout=[0.40])
    f = forecast(hist, d)
    # revenue 110, EBITDA 33, dep 10 (10% of 100), EBIT 23, tax 5.75, NI 17.25
    assert f["revenue"][-1] == pytest.approx(110.0)
    assert f["ebitda"][-1] == pytest.approx(33.0)
    assert f["ebit"][-1] == pytest.approx(23.0)
    assert f["net_income"][-1] == pytest.approx(17.25)
    assert f["dividends_paid"][-1] == pytest.approx(6.9)
    # capex 11, CFO = 17.25 + 10 = 27.25, net CF = 27.25 - 11 - 6.9 = 9.35
    assert f["cash"][-1] == pytest.approx(59.35)
    assert f["net_ppe"][-1] == pytest.approx(101.0)
    assert f["equity"][-1] == pytest.approx(150 + 17.25 - 6.9)
    assert abs(f["balance_check"][-1]) < 1e-9


def test_balance_sheet_balances_every_year_and_scenario(proj):
    d = default_drivers(proj.hist)
    outs, _ = run_scenarios(proj.hist, d, proj.valuation)
    for o in outs:
        assert max(abs(x) for x in o.fin["balance_check"]) < 1e-8, o.scenario.name


def test_balance_holds_with_borrowing_and_working_capital_swings(proj):
    d = default_drivers(proj.hist)
    d.values["net_borrowing"] = [50.0, -20.0, 30.0, -10.0, 0.0]
    d.values["receivable_days"] = [60, 65, 70, 55, 60]
    d.values["payout"] = [0.0, 0.5, 1.0, 0.3, 0.2]
    f = forecast(proj.hist, d)
    assert max(abs(x) for x in f["balance_check"]) < 1e-8


def test_forecast_uses_opening_balances_no_circularity(proj):
    d = default_drivers(proj.hist)
    f = forecast(proj.hist, d)
    i = proj.hist.n_hist
    assert f["interest_expense"][i] == pytest.approx(d["interest_rate"][0] * f["total_debt"][i - 1])
    assert f["other_income"][i] == pytest.approx(d["cash_yield"][0] * f["cash"][i - 1])


# ---- DCF integration ----
def test_fcff_identity(proj):
    d = default_drivers(proj.hist)
    f = forecast(proj.hist, d)
    res = run_dcf(f, proj.valuation)
    i = proj.hist.n_hist
    t0 = 0
    ebit = f["ebit"][i]
    expected = (ebit * (1 - d["tax_rate"][0]) + f["depreciation"][i] - f["capex"][i]
                - (f["nwc"][i] - f["nwc"][i - 1]))
    assert res.fcff[t0] == pytest.approx(expected)


def test_ev_to_equity_bridge(proj):
    d = default_drivers(proj.hist)
    f = forecast(proj.hist, d)
    res = run_dcf(f, proj.valuation)
    last = proj.hist.n_hist - 1
    assert res.net_debt == pytest.approx(f["total_debt"][last] - f["cash"][last])
    assert res.equity_value == pytest.approx(res.enterprise_value - res.net_debt)
    assert res.value_per_share == pytest.approx(res.equity_value / proj.valuation.shares)
    assert res.enterprise_value == pytest.approx(res.sum_pv_fcff + res.pv_terminal_value)


def test_sensitivity_center_equals_base(proj):
    d = default_drivers(proj.hist)
    res = run_dcf(forecast(proj.hist, d), proj.valuation)
    assert res.sensitivity[2][2] == pytest.approx(res.value_per_share)
    # value falls as WACC rises (columns) and rises as g rises (rows)
    assert res.sensitivity[2][0] > res.sensitivity[2][4]
    assert res.sensitivity[4][2] > res.sensitivity[0][2]


def test_scenarios_ordered_and_probabilities(proj):
    d = default_drivers(proj.hist)
    outs, weighted = run_scenarios(proj.hist, d, proj.valuation)
    v = {o.scenario.name: o.dcf.value_per_share for o in outs}
    assert v["Bear"] < v["Base"] < v["Bull"]
    assert weighted == pytest.approx(0.5 * v["Base"] + 0.25 * v["Bull"] + 0.25 * v["Bear"])
    bad = [Scenario("A", probability=0.6), Scenario("B", probability=0.6)]
    with pytest.raises(ValueError):
        run_scenarios(proj.hist, d, proj.valuation, bad)


def test_warnings_fire(proj):
    d = default_drivers(proj.hist)
    d.values["capex_pct"] = [0.01] * 5  # capex far below depreciation
    res = run_dcf(forecast(proj.hist, d), proj.valuation)
    assert any("capex is below depreciation" in w for w in res.warnings)


# ---- data integrity ----
def test_demo_data_validates_clean(proj):
    assert validate(proj.hist) == []


def test_validation_catches_imbalance(proj):
    raw = json.load(open(DEMO))
    raw["historical"]["items"]["cash"][2] += 25.0
    h = build_historical(raw["historical"]["years"], raw["historical"]["items"])
    msgs = [str(i) for i in validate(h)]
    assert any("does not balance" in m for m in msgs)
    assert any("cash change does not reconcile" in m for m in msgs)


def test_missing_data_is_never_estimated():
    raw = json.load(open(DEMO))
    del raw["historical"]["items"]["inventory"]
    with pytest.raises(DataError, match="inventory"):
        build_historical(raw["historical"]["years"], raw["historical"]["items"])
    raw = json.load(open(DEMO))
    raw["historical"]["items"]["inventory"][1] = None
    with pytest.raises(DataError, match="null"):
        build_historical(raw["historical"]["years"], raw["historical"]["items"])


def test_bad_year_order_rejected():
    raw = json.load(open(DEMO))
    with pytest.raises(DataError):
        build_historical([2025, 2024, 2023, 2022], raw["historical"]["items"])


def test_ratios_hand_check(proj):
    r = ratios(proj.hist)
    h = proj.hist
    assert r["gross_margin"][0] == pytest.approx(1 - h["cogs"][0] / h["revenue"][0])
    assert r["roe"][0] is None
    assert r["roe"][1] == pytest.approx(h["net_income"][1] / ((h["equity"][1] + h["equity"][0]) / 2))
    assert r["revenue_growth"][1] == pytest.approx(1150 / 1000 - 1)
    assert r["net_debt_to_ebitda"][3] == pytest.approx((h["total_debt"][3] - h["cash"][3]) / h["ebitda"][3])


# ---- real company data path ----
AP = os.path.join(ROOT, "data", "asian_paints", "project.json")


def test_asian_paints_history_clean_and_forecast_balances():
    p = load_project(AP)
    assert [i for i in validate(p.hist) if i.level == "error"] == []
    f = forecast(p.hist, p.drivers)
    assert max(abs(x) for x in f["balance_check"]) < 1e-7
    # historical cash reconciles exactly to the cash flow statement
    for i in range(1, p.hist.n_hist):
        assert abs(f["cash"][i] - f["cash"][i - 1] - f["net_cash_flow"][i]) < 0.02


def test_bridge_with_investments_associates_nci_and_roll_forward():
    p = load_project(AP)
    f = forecast(p.hist, p.drivers)
    res = run_dcf(f, p.valuation)
    last = p.hist.n_hist - 1
    vi0 = p.valuation
    assert vi0.associates_method == "ddm"
    assoc_ddm = f["associate_dividends"][last + 1] / (res.ke - res.terminal_growth)
    assert res.investments_in_associates == pytest.approx(assoc_ddm)
    expected_eq = (res.enterprise_value - f["total_debt"][last] + f["cash"][last] + f["investments"][last]
                   + assoc_ddm - f["minority_interest"][last] - vi0.other_debt_like)
    assert res.equity_value == pytest.approx(expected_eq)
    vi = p.valuation
    assert res.value_per_share == pytest.approx(
        res.equity_value / vi.shares * (1 + res.ke) ** vi.roll_forward_years - vi.dividends_since_valuation_date)
    assert res.sensitivity[2][2] == pytest.approx(res.value_per_share)


def test_associates_are_non_cash_in_forecast():
    p = load_project(AP)
    f = forecast(p.hist, p.drivers)
    i = p.hist.n_hist
    assert f["investments_in_associates"][i] == pytest.approx(
        f["investments_in_associates"][i - 1] + f["share_of_associates"][i] - f["associate_dividends"][i])
    assert f["cfo"][i] == pytest.approx(
        f["net_income"][i] + f["depreciation"][i] - f["share_of_associates"][i] - (f["nwc"][i] - f["nwc"][i - 1]))



def test_implied_terminal_growth_and_wacc_reproduce_price():
    from compthesis.analytics import implied_terminal_growth, implied_wacc
    p = load_project(AP)
    f = forecast(p.hist, p.drivers)
    res = run_dcf(f, p.valuation)
    import dataclasses
    held = dataclasses.replace(p.valuation, associates_value_override=res.investments_in_associates)
    g = implied_terminal_growth(f, p.valuation)
    assert run_dcf(f, held, 0.0, g - p.valuation.terminal_growth).value_per_share == pytest.approx(p.valuation.price, rel=1e-6)
    w = implied_wacc(f, p.valuation)
    assert run_dcf(f, held, w - res.wacc, 0.0).value_per_share == pytest.approx(p.valuation.price, rel=1e-6)


def test_three_stage_hand_calc():
    """One fade year by hand: NOPAT_N=100, FCFF_N=80 (reinvest 20%), g_start=10%, g=5%, RONIC_T=20%, w=10%."""
    from compthesis.valuation import fade_stage, terminal_value
    st = fade_stage(100.0, 80.0, 0.10, 0.05, 0.20, 1, 0.10, 5, False)
    # RONIC start = 10% / 20% = 50%; with L=1 year 1 is already at terminal values: g=5%, RONIC=20%
    assert st["ronic_start"][0] == pytest.approx(0.5)
    assert st["growth"][0] == pytest.approx(0.05) and st["ronic"][0] == pytest.approx(0.20)
    assert st["nopat"][0] == pytest.approx(105.0)
    assert st["fcff"][0] == pytest.approx(105.0 * (1 - 0.05 / 0.20))
    assert st["pv"][0] == pytest.approx(78.75 / 1.1 ** 6)
    # two fade years: midpoint values
    st2 = fade_stage(100.0, 80.0, 0.10, 0.05, 0.20, 2, 0.10, 5, False)
    assert st2["growth"][0] == pytest.approx(0.075) and st2["ronic"][0] == pytest.approx(0.35)
    assert terminal_value(0.0, st2["nopat"][-1], 0.10, 0.05, 0.20) == pytest.approx(st2["nopat"][-1] * 1.05 * 0.75 / 0.05)


def test_fade_zero_equals_two_stage():
    import dataclasses
    p = load_project(AP)
    f = forecast(p.hist, p.drivers)
    a = run_dcf(f, dataclasses.replace(p.valuation, fade_years=0))
    assert a.pv_stage2 == 0.0
    tv = res_tv = a.terminal_value
    assert tv == pytest.approx(a.build["nopat"][-1] * (1 + a.terminal_growth) * (1 - a.terminal_growth / p.valuation.ronic)
                               / (a.wacc - a.terminal_growth))


def test_segment_build_drives_revenue_growth():
    p = load_project(AP)
    sb = p.segments
    fc = sb.forecast(p.hist["revenue"][-1])
    assert p.drivers["revenue_growth"] == pytest.approx(fc["revenue_growth"])
    deco = sb.names[0]
    assert fc[deco][0] == pytest.approx(sb.base[deco] * 1.075 * 1.085)
    assert sum(sb.base.values()) == pytest.approx(35516.4, abs=0.05)   # MD&A segment total = reported net sales
    f = forecast(p.hist, p.drivers)
    assert f["revenue"][p.hist.n_hist] == pytest.approx(fc["revenue"][0])


def test_comps_hand_check():
    from compthesis.comps import load_peers, peer_rows, medians
    peers = load_peers(os.path.join(ROOT, "data", "asian_paints", "peers.json"))
    rows = {r.name: r for r in peer_rows(peers)}
    k = rows["Kansai Nerolac Paints"]
    assert k.ebitda == pytest.approx(8051.91 - 7077.31)
    assert k.market_cap == pytest.approx(182.80 * 80.87)
    assert k.ev == pytest.approx(182.80 * 80.87 + 82.68 + 220.05 - 2591.08 - 24.93)
    assert k.norm_pat == pytest.approx(589.47 + 63.15 * (1 - 0.2517))
    med = medians(list(rows.values()))
    inc = [r for r in rows.values() if r.include]
    assert len(inc) == 3
    assert med["ev_ebitda"] == pytest.approx(sorted(r.ev_ebitda for r in inc)[1])


def test_reported_mapping_detects_transcription_error(tmp_path):
    import shutil
    from compthesis.reported import load_reported, map_to_schema
    d = os.path.join(ROOT, "data", "asian_paints")
    rep = json.load(open(os.path.join(d, "reported.json")))
    rep["years"]["2025"]["balance_sheet"]["inventories"] += 10.0   # simulated typo
    json.dump(rep, open(tmp_path / "reported.json", "w"))
    r = load_reported(str(tmp_path / "reported.json"), os.path.join(d, "mapping.json"))
    _, fails = map_to_schema(r)
    assert any("FY2025 Total assets" in f for f in fails)
    r_ok = load_reported(os.path.join(d, "reported.json"), os.path.join(d, "mapping.json"))
    assert map_to_schema(r_ok)[1] == []



def test_value_driver_terminal_value_hand_calc():
    from compthesis.valuation import terminal_value
    # NOPAT 100, g 5%, RONIC 20% -> reinvest 25%, FCF 78.75 next year, / (10% - 5%) = 1575
    assert terminal_value(0.0, 100.0, 0.10, 0.05, 0.20) == pytest.approx(100 * 1.05 * 0.75 / 0.05)
    # RONIC = WACC: growth adds no value -> TV equals NOPAT_next / WACC... with NOPAT growth: N(1+g)/w
    assert terminal_value(0.0, 100.0, 0.10, 0.05, 0.10) == pytest.approx(100 * 1.05 / 0.10)


def test_associate_dividends_and_nci_flow_through_forecast():
    p = load_project(AP)
    f = forecast(p.hist, p.drivers)
    i = p.hist.n_hist
    assert f["associate_dividends"][i] == pytest.approx(f["share_of_associates"][i] * p.drivers["associates_payout"][0])
    assert f["other_investing"][i] == pytest.approx(f["associate_dividends"][i])
    ratio = p.hist["nci_share_of_profit"][-1] / p.hist["net_income"][-1]
    assert f["nci_share_of_profit"][i] == pytest.approx(f["net_income"][i] * ratio)
    assert f["minority_interest"][i] == pytest.approx(
        f["minority_interest"][i - 1] + f["nci_share_of_profit"][i] * (1 - p.drivers["payout"][0]))
    assert f["goodwill"][i] == f["goodwill"][i - 1]


def test_pidilite_historicals_tie_out_and_reconcile():
    """Second company: same schema, no engine changes; every reported total ties and cash reconciles."""
    import os
    from compthesis.reported import load_reported, map_to_schema
    from compthesis.schema import validate
    d = os.path.join(os.path.dirname(__file__), "..", "data", "pidilite")
    rep = load_reported(os.path.join(d, "reported.json"), os.path.join(d, "mapping.json"))
    hist, fails = map_to_schema(rep)
    assert fails == []
    assert not [i for i in (validate(hist) or []) if getattr(i, "level", "") == "error"]
