"""The company in one minute: every line a reader sees at the top of a company, for models made by hand and by rule."""
import os

import pytest
from fastapi.testclient import TestClient

from api.app import app
from compthesis import glance as gl
from compthesis import universe as uni
from compthesis.forecast import forecast
from compthesis.schema import load_project
from compthesis.valuation import run_dcf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
client = TestClient(app)
HAND = ["asian_paints", "pidilite", "hdfc_bank"]
ROWS = [r for r in uni.index() if r["id"] not in uni.FULL]
# a spread over the whole list, not only its first letters
SOME = [r["id"] for r in ROWS if r["engine"] != "none"][::110] + [r["id"] for r in ROWS if r["engine"] == "none"][::120] + ["lici", "icicibank", "bajfinance", "eternal", "tatasteel", "licnetfnifty50etf"]
SOME = HAND + [c for c in dict.fromkeys(SOME) if any(r["id"] == c for r in ROWS)]


def _get(cid):
    r = client.get(f"/api/companies/{cid}")
    assert r.status_code == 200, cid
    return r.json()


# ---------------------------------------------------------------- what the page shows
@pytest.mark.parametrize("cid", SOME)
def test_the_minute_the_hundred_and_the_checks_hold_together(cid):
    m = _get(cid)
    assert {"sale", "outlook", "glance"} <= set(m)
    g = m["glance"]
    if g is None:
        assert m["engine"] == "none"
        return
    for s in g["minute"]:
        assert len(s["years"]) == len(s["vals"]) and s["years"] == sorted(s["years"]) and s["line"] and "nan" not in s["line"] and "None" not in s["line"]
        assert "other" not in s or len(s["other"]) == len(s["vals"])
    h = g["hundred"]
    if h:
        for k, p in (("now", "profit"), ("then", "profit_then")):
            if h[p] is not None:
                assert sum(x[k] for x in h["parts"]) + h[p] == pytest.approx(100, abs=0.4), (cid, k)
        assert all(x["now"] >= 0 for x in h["parts"])
    asked = [q["q"] for q in g["health"]]
    assert len(asked) == len(set(asked)) and all(isinstance(q["ok"], bool) and q["a"] and q["rule"] and q["short"] for q in g["health"])
    assert not any("score" in str(q).lower() for q in g["health"])
    assert g["mix"] == [] or sum(x["share"] for x in g["mix"]) == pytest.approx(1, abs=0.001)


@pytest.mark.parametrize("cid", SOME)
def test_the_sale_rebuilds_the_value_and_the_price(cid):
    m = _get(cid)
    s, r = m["sale"], m["result"]
    if s is None:
        return
    assert r["value"] is not None
    assert s["held"] + s["each"] * s["own"] == pytest.approx(r["value"], abs=max(0.02, 1e-4 * abs(r["value"])))
    if s["need"] is not None:
        assert s["held"] + s["each"] * s["need"] == pytest.approx(r["price"], abs=max(0.02, 1e-4 * r["price"]))
        if 0.05 < s["need"] <= 200:
            assert any("whole business" in x["what"] and x["v"] == pytest.approx(s["need"], abs=0.051) for x in m["needs"])


@pytest.mark.parametrize("cid", SOME)
def test_the_outlook_counts_from_the_last_reported_year(cid):
    m = _get(cid)
    o = m["outlook"]
    if o is None:
        return
    assert o["years"] == m["years"] and o["n_hist"] == m["n_hist"]
    for row in o["rows"]:
        last = o["n_hist"] - 1
        for s in row["steps"]:
            assert s["year"] == o["years"][last + s["n"]] and s["v"] == row["vals"][last + s["n"]]
            if s["change"] is not None:
                assert row["vals"][last] * (1 + s["change"]) == pytest.approx(s["v"], rel=1e-3, abs=0.01)


def test_a_case_moves_the_sale_with_it():
    base = _get("asian_paints")
    body = client.post("/api/companies/asian_paints/case", json={"valuation": {}, "drivers": {}}).json()
    assert body["sale"] == base["sale"] and "glance" not in body


# ---------------------------------------------------------------- the sum behind the sale, done another way
def test_the_multiple_is_what_the_model_leaves_after_ten_years():
    """Add up everything the model expects after year ten, in that year's money, and divide by that year's profit."""
    p = load_project(os.path.join(ROOT, "data", "asian_paints", "project.json"))
    r = run_dcf(forecast(p.hist, p.drivers), p.valuation)
    st, w, n = r.stage2, r.wacc, len(r.fcff) + 5
    # stage two after its fifth year, then growth for ever, both already in today's money
    left = (sum(st["pv"][5:]) + r.pv_terminal_value) * (1 + w) ** n
    s = gl.sale_firm(r, p.valuation, p.hist.years[-1], 1.0)
    assert left / st["nopat"][4] == pytest.approx(s["own"], rel=1e-3)
    assert s["year"] == p.hist.years[-1] + n and s["profit"] == pytest.approx(st["nopat"][4], abs=0.01)


def test_a_loss_in_the_sale_year_leaves_nothing_to_price():
    assert gl.sale(2036, -5.0, 10, 1, 50, 60, None, "firm") is None
    s = gl.sale(2036, 100.0, held=200, each=20, value=500, price=1000, now=70, kind="firm")
    assert s["own"] == 15 and s["need"] == 40
    assert gl.sale(2036, 100.0, held=200, each=20, value=500, price=150, now=70, kind="firm")["need"] is None      # the cash alone covers the price
    assert gl.need_line(None) is None and gl.need_line(dict(s, need=900)) is None


# ---------------------------------------------------------------- the rules, on figures simple enough to check by eye
def _row(y, **k):
    x = dict(y=y, sales=1000.0, other_income=0.0, associates=0.0, goods=500.0, staff=100.0, running=100.0, wear=50.0, interest=20.0, one_off=0.0, tax=60.0, pat=170.0, ebitda=300.0, ebit=250.0,
             cfo=200.0, capex=100.0, debt=300.0, liquid=100.0, equity=1000.0, due_in=300.0, due_out=200.0)
    x.update(k)
    return x


def _ok(rows, q, **k):
    return next(x["ok"] for x in gl.health("ordinary", rows, **k) if x["q"].startswith(q))


def test_each_check_turns_on_its_own_figure():
    base = [_row(2024), _row(2025), _row(2026)]
    assert all(q["ok"] for q in gl.health("ordinary", base, cost=0.12))
    last = lambda **k: base[:2] + [_row(2026, **k)]
    assert not _ok(last(pat=-1.0), "Has it made a profit")
    assert not _ok(last(ebitda=290.0), "Does it keep more")
    assert not _ok(base, "Does its money earn", cost=0.15)                                   # 250 after 25.17% tax, on 1300, is 14.4%
    assert _ok(base, "Does its money earn", cost=0.14)
    assert not _ok(last(cfo=50.0), "Does profit turn into cash")
    assert not _ok(last(capex=500.0), "Does the business pay")
    assert not _ok(last(interest=90.0), "Can it pay its interest")
    assert not _ok(last(debt=1200.0), "Could it clear its debt")
    assert not _ok(last(due_out=310.0), "Can it meet the next year")
    assert "Does its money earn more than investors ask for?" not in [q["q"] for q in gl.health("ordinary", base)]      # no model, no cost of capital


def test_a_figure_that_prints_the_same_never_fails():
    assert gl._beats(0.18796, 0.18804) and not gl._beats(0.187, 0.188)


def test_a_hundred_puts_a_credit_on_the_side_it_belongs():
    h = gl.hundred("ordinary", [_row(2025), _row(2026, tax=-30.0, pat=260.0)])
    assert "tax" in [p["key"] for p in h["parts"]] and next(p["now"] for p in h["parts"] if p["key"] == "tax") == 0          # it was there the year before
    assert h["from_sales"] == pytest.approx(1000 / 1030 * 100, abs=0.01) and h["profit"] == pytest.approx(260 / 1030 * 100, abs=0.01)
    assert gl.hundred("ordinary", [_row(2026, sales=1.0, pat=-900.0)]) is None                                               # hardly any income


def test_older_filings_with_a_mistyped_profit_are_caught():
    """Some older filings give a profit for the year that none of their own lines add up to. The line is then not used."""
    P = {"ProfitLossForPeriod": 9999.0, "ProfitBeforeTax": 400.0, "TaxExpense": 100.0, "ProfitOrLossAttributableToNonControllingInterests": 10.0}
    assert gl.early_profit(P, 290.0) == 300.0
    assert gl.early_profit(dict(P, ProfitLossForPeriod=300.0), 290.0) == 300.0
    assert all(1000 < v < 10000 for v in _get("asian_paints")["glance"]["minute"][1]["vals"])


# ---------------------------------------------------------------- the front page
def test_the_list_says_how_many_companies_have_a_model():
    u = client.get("/api/universe").json()
    assert u["models"] == sum(r["engine"] != "none" for r in uni.index()) and 0 < u["models"] < len(u["rows"])


def test_a_lenders_workbook_works_out_the_same_value(tmp_path):
    """The residual income workbook, recalculated by a spreadsheet program, lands on the value the page shows."""
    import shutil
    import subprocess
    from openpyxl import load_workbook
    if not shutil.which("soffice"):
        pytest.skip("needs LibreOffice")
    r = client.get("/api/companies/icicibank/files/model")
    assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"]
    p = tmp_path / "m.xlsx"
    p.write_bytes(r.content)
    subprocess.run(["soffice", "--headless", "--calc", "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", str(tmp_path / "o"), str(p)], check=True, capture_output=True, timeout=180)
    v = load_workbook(tmp_path / "o" / "m.xlsx", data_only=True)["Valuation"]["B36"].value
    assert v == pytest.approx(_get("icicibank")["result"]["value"], abs=0.01)


@pytest.mark.parametrize("cid", ["tcs", "icicibank", "kohinoor"])
def test_every_company_with_filings_has_a_pdf_summary(cid):
    r = client.get(f"/api/companies/{cid}/files/onepager")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:5] == b"%PDF-" and len(r.content) > 20000
