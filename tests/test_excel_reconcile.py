"""Recalculate the exported workbook in LibreOffice and reconcile to the Python engine."""
import os, shutil, subprocess, tempfile
import pytest
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter as L

from compthesis.schema import load_project
from compthesis.forecast import forecast, default_drivers
from compthesis.valuation import run_dcf, run_scenarios, DEFAULT_SCENARIOS
from compthesis.excel import export_workbook, MODEL_LAYOUT, model_rows as excel_model_rows
from compthesis import analytics

ROOT = os.path.dirname(os.path.dirname(__file__))
pytestmark = pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice not installed")


def recalc(path, outdir):
    subprocess.run(["soffice", "--headless", "--calc", "--convert-to", "xlsx:Calc MS Excel 2007 XML",
                    "--outdir", outdir, path], check=True, capture_output=True, timeout=180)
    return os.path.join(outdir, os.path.basename(path))


@pytest.fixture(scope="module")
def built():
    p = load_project(os.path.join(ROOT, "examples", "demo_company.json"))
    d = default_drivers(p.hist)
    fin = forecast(p.hist, d)
    outs, w = run_scenarios(p.hist, d, p.valuation)
    tmp = tempfile.mkdtemp()
    src = os.path.join(tmp, "m.xlsx")
    export_workbook(src, p.company, p.ticker, p.unit, fin, p.valuation, DEFAULT_SCENARIOS, outs, w)
    wb = load_workbook(recalc(src, os.path.join(tmp, "rc")), data_only=True)
    return p, d, fin, wb, tmp, src


def model_rows():
    rows, r = {}, 6
    for key, _ in MODEL_LAYOUT:
        if key == "h":
            r += 1
        else:
            rows[key] = r
        r += 1
    return rows


def test_model_matches_python(built):
    p, d, fin, wb, *_ = built
    ws = wb["Model"]
    rows = model_rows()
    keys = [k for k in rows if k != "cash_recon"]
    for key in keys:
        for j in range(fin.n):
            xl = ws[f"{L(3 + j)}{rows[key]}"].value
            py = fin.r[key][j]
            assert xl == pytest.approx(py, rel=1e-9, abs=1e-6), f"{key} col {j}: excel {xl} vs python {py}"


def test_dcf_matches_python(built):
    p, d, fin, wb, *_ = built
    res = run_dcf(fin, p.valuation)
    ws = wb["DCF"]
    pairs = {"C14": res.ke, "C19": res.wacc_base, "C21": res.wacc, "C22": res.terminal_growth,
             "C39": res.sum_pv_fcff, "C41": res.terminal_value, "C42": res.pv_terminal_value,
             "C43": res.enterprise_value, "C46": res.net_debt, "C47": res.equity_value,
             "C49": res.value_per_share, "C51": res.upside, "C55": res.tv_share_of_ev,
             "C56": res.implied_exit_multiple, "C57": res.exit_cross_value_per_share,
             "F48": res.value_per_share_fye}
    for addr, py in pairs.items():
        assert ws[addr].value == pytest.approx(py, rel=1e-9), addr
    assert ws["C52"].value == res.rating
    # FCFF row
    for t in range(fin.n_forecast):
        assert ws[f"{L(3 + fin.n_hist + t)}33"].value == pytest.approx(res.fcff[t], rel=1e-9)
    # sensitivity grid: rows = g, cols = wacc
    for m in range(5):
        for k in range(5):
            assert ws[f"{L(3 + k)}{63 + m}"].value == pytest.approx(res.sensitivity[m][k], rel=1e-9)


def overall(wb):
    ws = wb["Checks"]
    for r in range(1, ws.max_row + 1):
        if ws[f"A{r}"].value == "Overall":
            return ws[f"B{r}"].value
    raise AssertionError("no Overall row")


def test_checks_pass(built):
    wb = built[3]
    assert overall(wb) in ("ALL CHECKS PASS", "PASS WITH WARNINGS")
    assert wb["Cover"]["B13"].value == overall(wb)


def test_scenario_switch_matches_python(built):
    """Flip the live switch to Bull/Bear in the workbook; value per share must equal the Python scenario run."""
    p, d, fin, wb, tmp, src = built
    outs, _ = run_scenarios(p.hist, d, p.valuation)
    for idx, name in ((2, "Bull"), (3, "Bear")):
        from openpyxl import load_workbook as lw
        w2 = lw(src)
        w2["Assumptions"]["C3"].value = idx
        f2 = os.path.join(tmp, f"sw{idx}.xlsx")
        w2.save(f2)
        xl = load_workbook(recalc(f2, os.path.join(tmp, f"rc{idx}")), data_only=True)
        py = [o for o in outs if o.scenario.name == name][0].dcf.value_per_share
        assert xl["DCF"]["C49"].value == pytest.approx(py, rel=1e-9), name


def test_mid_year_and_negative_ni_edge_case_reconcile():
    """Mid-year convention + stress drivers (borrowing, high payout, loss year) must match Excel exactly."""
    import dataclasses
    p = load_project(os.path.join(ROOT, "examples", "demo_company.json"))
    d = default_drivers(p.hist)
    d.values["net_borrowing"] = [50.0, -20.0, 30.0, -10.0, 0.0]
    d.values["cogs_pct"] = [0.80, 0.54, 0.54, 0.54, 0.54]   # year 1 loss-making -> exercises MAX(0, ...) branches
    d.values["payout"] = [0.5, 0.5, 1.0, 0.3, 0.2]
    vi = dataclasses.replace(p.valuation, mid_year=True)
    fin = forecast(p.hist, d)
    res = run_dcf(fin, vi)
    tmp = tempfile.mkdtemp()
    src = os.path.join(tmp, "s.xlsx")
    export_workbook(src, p.company, p.ticker, p.unit, fin, vi)
    wb = load_workbook(recalc(src, os.path.join(tmp, "rc")), data_only=True)
    ws = wb["DCF"]
    assert fin["net_income"][p.hist.n_hist] < 0
    assert ws["C49"].value == pytest.approx(res.value_per_share, rel=1e-9)
    assert ws["C43"].value == pytest.approx(res.enterprise_value, rel=1e-9)
    for m in range(5):
        for k in range(5):
            assert ws[f"{L(3 + k)}{63 + m}"].value == pytest.approx(res.sensitivity[m][k], rel=1e-9)
    mws = wb["Model"]
    rows = model_rows()
    for key in ("cash", "equity", "tax_expense", "dividends_paid", "long_term_debt", "net_income"):
        for j in range(fin.n):
            assert mws[f"{L(3 + j)}{rows[key]}"].value == pytest.approx(fin.r[key][j], rel=1e-9, abs=1e-6), (key, j)


def test_real_company_asian_paints_reconciles():
    """Real data path: investments, leases, associates, NCI, exceptional items, mid-year, roll-forward."""
    path = os.path.join(ROOT, "data", "asian_paints", "project.json")
    p = load_project(path)
    fin = forecast(p.hist, p.drivers)
    res = run_dcf(fin, p.valuation)
    outs, w = run_scenarios(p.hist, p.drivers, p.valuation)
    tmp = tempfile.mkdtemp()
    src = os.path.join(tmp, "ap.xlsx")
    export_workbook(src, p.company, p.ticker, p.unit, fin, p.valuation, p.scenarios, outs, w,
                    notes=p.notes, reported=p.reported,
                    engine_checks={"operating_grid": analytics.operating_grid(p.hist, p.drivers, p.valuation)})
    wb = load_workbook(recalc(src, os.path.join(tmp, "rc")), data_only=True)
    ws = wb["DCF"]
    for addr, py in {"C21": res.wacc, "C43": res.enterprise_value, "C47": res.equity_value,
                     "F48": res.value_per_share_fye, "C49": res.value_per_share, "C57": res.exit_cross_value_per_share}.items():
        assert ws[addr].value == pytest.approx(py, rel=1e-9), addr
    for m in range(5):
        for k in range(5):
            assert ws[f"{L(3 + k)}{63 + m}"].value == pytest.approx(res.sensitivity[m][k], rel=1e-9)
    mws = wb["Model"]
    rows = model_rows()
    for key in [k for k in rows if k != "cash_recon"]:
        for j in range(fin.n):
            assert mws[f"{L(3 + j)}{rows[key]}"].value == pytest.approx(fin.r[key][j], rel=1e-9, abs=1e-6), (key, j)
    assert overall(wb) in ("ALL CHECKS PASS", "PASS WITH WARNINGS")
    for wsx in wb:
        for row in wsx.iter_rows():
            for c in row:
                assert not (isinstance(c.value, str) and c.value.startswith("#")), (wsx.title, c.coordinate, c.value)



@pytest.fixture(scope="module")
def ap_built():
    p = load_project(os.path.join(ROOT, "data", "asian_paints", "project.json"))
    fin = forecast(p.hist, p.drivers)
    res = run_dcf(fin, p.valuation)
    outs, w = run_scenarios(p.hist, p.drivers, p.valuation, p.scenarios)
    tmp = tempfile.mkdtemp()
    src = os.path.join(tmp, "ap2.xlsx")
    from compthesis.comps import load_peers
    export_workbook(src, p.company, p.ticker, p.unit, fin, p.valuation, p.scenarios, outs, w,
                    notes=p.notes, reported=p.reported, segments=p.segments, peers=load_peers(p.peers_path),
                    engine_checks={"operating_grid": analytics.operating_grid(p.hist, p.drivers, p.valuation),
                                   "implied_g": analytics.implied_terminal_growth(fin, p.valuation),
                                   "price_at_export": p.valuation.price})
    wb = load_workbook(recalc(src, os.path.join(tmp, "rc")), data_only=True)
    raw = load_workbook(src)
    return p, fin, res, outs, w, wb, raw


def test_actuals_are_formulas_on_reported_sheet(ap_built):
    p, fin, res, outs, w, wb, raw = ap_built
    rows = model_rows()
    ws_raw = raw["Model"]
    for key in ("revenue", "cash", "investments", "net_borrowings", "other_financing", "equity"):
        for j in range(p.hist.n_hist):
            f = ws_raw[f"{L(3 + j)}{rows[key]}"].value
            assert isinstance(f, str) and f.startswith("=") and "Reported!" in f, (key, j, f)
            assert wb["Model"][f"{L(3 + j)}{rows[key]}"].value == pytest.approx(fin.r[key][j], abs=1e-6)


def test_reported_tieouts_are_zero(ap_built):
    wb = ap_built[5]
    ws = wb["Reported"]
    found = 0
    for r in range(1, ws.max_row + 1):
        if str(ws[f"A{r}"].value).startswith("Tie-outs"):
            for rr_ in range(r + 1, r + 9):
                for j in range(5):
                    assert abs(ws[f"{L(3 + j)}{rr_}"].value) < 0.015, (ws[f"A{rr_}"].value, j)
                found += 1
    assert found == 8


def test_live_scenarios_match_python(ap_built):
    p, fin, res, outs, w, wb, raw = ap_built
    ws = wb["Scenarios"]
    for i, o in enumerate(outs):
        assert ws[f"A{5 + i}"].value == o.scenario.name
        assert ws[f"G{5 + i}"].value == pytest.approx(o.dcf.wacc, rel=1e-9)
        assert ws[f"H{5 + i}"].value == pytest.approx(o.dcf.enterprise_value, rel=1e-9)
        assert ws[f"I{5 + i}"].value == pytest.approx(o.dcf.value_per_share, rel=1e-9)
        assert ws[f"K{5 + i}"].value == o.dcf.rating
    assert ws["I9"].value == pytest.approx(w, rel=1e-9)
    # every scenario sheet's model equals the Python scenario forecast
    rows = model_rows()
    for o, sname in zip(outs, ["Scn_Base", "Scn_Bull", "Scn_Bear"]):
        for key in ("revenue", "net_income", "cash", "equity", "balance_check"):
            for j in range(o.fin.n):
                assert wb[sname][f"{L(3 + j)}{rows[key]}"].value == pytest.approx(o.fin.r[key][j], rel=1e-9, abs=1e-6)


def test_market_implied_and_exit_grid_match_python(ap_built):
    p, fin, res, outs, w, wb, raw = ap_built
    ws = wb["DCF"]
    m = analytics.multiples(fin, res)
    assert ws["C72"].value == pytest.approx(m["market_ev"], rel=1e-9)
    assert ws["C73"].value == pytest.approx(m["ev_ebitda_trailing"], rel=1e-9)
    assert ws["C74"].value == pytest.approx(m["ev_ebitda_forward"], rel=1e-9)
    assert ws["C75"].value == pytest.approx(m["pe_trailing"], rel=1e-9)
    assert ws["C76"].value == pytest.approx(m["pe_forward"], rel=1e-9)
    g = analytics.implied_terminal_growth(fin, p.valuation)
    assert ws["C80"].value == pytest.approx(g, rel=1e-12)   # engine value written at export
    eg = analytics.wacc_exit_grid(fin, p.valuation, res)
    for mi in range(5):
        assert ws[f"B{86 + mi}"].value == pytest.approx(eg["multiples"][mi], rel=1e-12)
        for k in range(5):
            assert ws[f"{L(3 + k)}{86 + mi}"].value == pytest.approx(eg["grid"][mi][k], rel=1e-9)
    # centre of the exit grid equals the single exit-multiple cross-check
    assert eg["grid"][2][2] == pytest.approx(res.exit_cross_value_per_share, rel=1e-9)


def test_assumption_notes_written(ap_built):
    p, *_, raw = ap_built
    ws = raw["Assumptions"]
    texts = [c.value for row in ws.iter_rows() for c in row if isinstance(c.value, str)]
    for key in ("revenue_growth", "cogs_pct", "capex_pct", "tax_rate"):
        assert p.notes[key] in texts



def test_three_stage_and_segments_and_comps_match_python(ap_built):
    p, fin, res, outs, w, wb, raw = ap_built
    from compthesis.comps import load_peers, peer_rows, subject_row, medians, implied_values
    ws = wb["DCF"]
    assert p.valuation.fade_years == 10
    st = res.stage2
    for s_ in range(10):
        col = L(3 + s_)
        assert ws[f"{col}94"].value == pytest.approx(st["growth"][s_], rel=1e-9)
        assert ws[f"{col}95"].value == pytest.approx(st["ronic"][s_], rel=1e-9)
        assert ws[f"{col}97"].value == pytest.approx(st["nopat"][s_], rel=1e-9)
        assert ws[f"{col}100"].value == pytest.approx(st["pv"][s_], rel=1e-9)
    for s_ in range(10, 15):
        assert ws[f"{L(3 + s_)}100"].value == 0
    assert ws["C102"].value == pytest.approx(st["ronic_start"][0], rel=1e-9)
    assert ws["C103"].value == pytest.approx(res.pv_stage2, rel=1e-9)
    assert ws["C41"].value == pytest.approx(res.terminal_value, rel=1e-9)
    assert ws["C42"].value == pytest.approx(res.pv_terminal_value, rel=1e-9)
    # segments sheet growth feeds assumptions
    a = wb["Assumptions"]
    for t in range(fin.n_forecast):
        assert a[f"{L(3 + fin.n_hist + t)}14"].value == pytest.approx(p.drivers["revenue_growth"][t], rel=1e-9)
    # comps
    peers = load_peers(p.peers_path)
    rows = peer_rows(peers)
    c = wb["Comps"]
    for i, r in enumerate(rows):
        rr = 16 + i
        assert c[f"G{rr}"].value == pytest.approx(r.ev_ebitda, rel=1e-9)
        assert c[f"I{rr}"].value == pytest.approx(r.pe, rel=1e-9)
        assert c[f"J{rr}"].value == pytest.approx(r.pb, rel=1e-9)
    sub = subject_row(p.company, fin, res, peers["statutory_tax_rate_for_normalisation"])
    assert c["G15"].value == pytest.approx(sub.ev_ebitda, rel=1e-9)
    assert c["I15"].value == pytest.approx(sub.pe, rel=1e-9)
    med = medians(rows)
    assert c["G21"].value == pytest.approx(med["ev_ebitda"], rel=1e-9)
    iv = implied_values(sub, med, res)
    assert c["C25"].value == pytest.approx(iv["ev_ebitda"], rel=1e-9)
    assert c["C26"].value == pytest.approx(iv["pe"], rel=1e-9)
    assert c["C27"].value == pytest.approx(iv["pb"], rel=1e-9)
