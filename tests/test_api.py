"""Web API: same numbers as the engine."""
import os

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from api.app import app  # noqa: E402
from compthesis.forecast import forecast  # noqa: E402
from compthesis.schema import load_project  # noqa: E402
from compthesis.valuation import run_dcf  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
client = TestClient(app)


def test_companies_and_detail_match_engine():
    r = client.get("/api/companies").json()
    ids = {c["id"] for c in r}
    assert {"asian_paints", "pidilite"} <= ids
    p = load_project(os.path.join(ROOT, "data", "pidilite", "project.json"))
    v = run_dcf(forecast(p.hist, p.drivers), p.valuation).value_per_share
    d = client.get("/api/companies/pidilite").json()
    assert abs(d["valuation"]["value_per_share"] - v) < 0.01
    assert d["checks"]["tieout_failures"] == []
    assert len(d["years"]) == 10 and d["n_hist"] == 5


def test_revalue_zero_overrides_equals_base_and_moves_with_wacc():
    base = client.get("/api/companies/asian_paints").json()["valuation"]["value_per_share"]
    same = client.post("/api/companies/asian_paints/revalue", json={}).json()["valuation"]["value_per_share"]
    assert abs(same - base) < 0.01
    lower = client.post("/api/companies/asian_paints/revalue", json={"wacc_delta": 0.01}).json()["valuation"]["value_per_share"]
    assert lower < base


def test_revalue_rejects_out_of_range():
    assert client.post("/api/companies/asian_paints/revalue", json={"wacc_delta": 0.5}).status_code == 422


def test_unknown_company_404():
    assert client.get("/api/companies/nope").status_code == 404


def test_extract_endpoint():
    pdf = os.path.join(ROOT, "data", "pidilite", "sources", "Pidilite_FY2026_Consolidated_Financial_Statements.pdf")
    if not os.path.exists(pdf):
        pytest.skip("annual-report PDFs not downloaded (see data/SOURCES.md)")
    with open(pdf, "rb") as f:
        r = client.post("/api/extract", files={"file": ("p.pdf", f, "application/pdf")})
    j = r.json()
    assert r.status_code == 200 and j["years"] == [2026, 2025]
    assert all(c["ok"] for c in j["checks"])


def test_bank_company_served():
    r = client.get("/api/companies").json()
    hb = [c for c in r if c["id"] == "hdfc_bank"][0]
    assert hb.get("engine") == "bank" and "error" not in hb
    d = client.get("/api/companies/hdfc_bank").json()
    assert d["engine"] == "bank" and d["valuation"]["rating"] in ("BUY", "HOLD", "SELL")
    assert d["peers"] and len(d["peers"]["rows"]) == 4
    for kind in ("model", "report", "onepager"):
        assert d["files"][kind], kind
        assert client.get(d["files"][kind]).status_code == 200


def test_bank_whatif():
    url = "/api/companies/hdfc_bank/revalue-bank"
    base = client.get("/api/companies/hdfc_bank").json()["valuation"]
    assert client.post(url, json={}).json()["value_per_share"] == pytest.approx(base["value_per_share"], abs=0.01)
    v = lambda **o: client.post(url, json=o).json()["value_per_share"]
    b = base["value_per_share"]
    assert v(ke_delta=-0.01) > b > v(ke_delta=0.01)
    assert v(long_run_roe=0.18) > b and v(nim_delta=0.002) > b > v(credit_cost_delta=0.002)
    # the implied ROE shown on the page must reproduce the price
    assert v(long_run_roe=base["implied_long_run_roe"]) == pytest.approx(base["price"], abs=0.5)
    # same grid as the sensitivity table
    sens = client.get("/api/companies/hdfc_bank").json()["sensitivity"]
    assert v(ke_delta=-0.01, long_run_roe=sens["roe_lr"][4]) == pytest.approx(sens["grid"][4][0], abs=0.1)
    assert client.post(url, json={"ke_delta": 0.5}).status_code == 422
    assert client.post("/api/companies/pidilite/revalue-bank", json={}).status_code == 400
    assert client.post("/api/companies/hdfc_bank/revalue", json={}).status_code == 400


def test_company_list_method_and_price_date():
    rows = {c["id"]: c for c in client.get("/api/companies").json()}
    assert rows["hdfc_bank"]["method"] == "Residual income" and rows["pidilite"]["method"] == "Three-stage DCF"
    assert all(c["price_date"] == "2026-12-22" for c in rows.values())


def test_public_mode_switches_off_upload_and_local_ai(monkeypatch):
    import api.app as m
    assert client.get("/api/health").json()["features"] == {"extract": True, "local_ai": True}
    monkeypatch.setattr(m, "PUBLIC", True)
    assert client.get("/api/health").json()["features"] == {"extract": False, "local_ai": False}
    r = client.post("/api/extract", files={"file": ("p.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 403
    assert client.get("/api/companies/pidilite/flags?ai=true").json()["commentary"]["source"] == "rules"
