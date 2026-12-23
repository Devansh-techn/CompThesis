"""Bank workbook: recalculated in LibreOffice it must equal the Python bank engine."""
import json
import os
import shutil
import subprocess
import tempfile

import openpyxl
import pytest

from compthesis.bank import load_bank, sensitivity, value_bank
from compthesis.bank_excel import export_bank_workbook

ROOT = os.path.join(os.path.dirname(__file__), "..")
P = os.path.join(ROOT, "data", "hdfc_bank", "project.json")
pytestmark = pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice not installed")


def test_bank_workbook_reconciles():
    raw, h, d, vi = load_bank(P)
    r, s = value_bank(h, d, vi), sensitivity(h, d, vi)
    with tempfile.TemporaryDirectory() as t:
        src = os.path.join(t, "m.xlsx")
        from compthesis.bank_peers import load_peers, metrics
        raw["_peers"] = load_peers(os.path.dirname(P))
        cells = export_bank_workbook(src, raw, h, d, vi)
        out = os.path.join(t, "out")
        subprocess.run(["soffice", "--headless", "--calc", "--convert-to", "xlsx:Calc MS Excel 2007 XML", "--outdir", out, src],
                       check=True, capture_output=True, timeout=180)
        wb = openpyxl.load_workbook(os.path.join(out, "m.xlsx"), data_only=True)
    g = lambda ref: wb[ref.split("!")[0]][ref.split("!")[1]].value
    assert abs(g(cells["value_per_share"]) - r.value_per_share) < 1e-6
    assert abs(g(cells["bank_equity"]) - r.bank_equity_value) < 1e-3
    assert abs(g(cells["pat_last"]) - r.rows["pat"][-1]) < 1e-3
    assert g(cells["rating"]) == r.rating and g(cells["overall"]) == "ALL CHECKS PASS"
    m = metrics(raw["_peers"], vi.risk_free_rate, vi.equity_risk_premium, vi.terminal_growth)
    assert abs(g(cells["peer_pb_value"]) - m["implied"]["pb"]["mid"]) < 1e-6
    assert abs(g(cells["peer_pe_value"]) - m["implied"]["pe"]["mid"]) < 1e-6
    sh = wb["Sens"]
    assert max(abs(sh.cell(4 + i, 3 + j).value - s["grid"][i][j]) for i in range(5) for j in range(5)) < 1e-6


def test_bank_report_html_numbers_from_model():
    from compthesis.bank_report import BankReportData, render_html
    d = BankReportData(P)
    html = render_html(d)
    assert "{{" not in html["full"] and "{{" not in html["onepager"]
    assert f"₹{d.r.value_per_share:,.0f}" in html["onepager"] and d.r.rating in html["full"]
    hi = max(max(r) for r in d.sens["grid"])
    assert ("cells are below" in html["full"]) == (hi < d.r.price)
    d.content["headline"] += " {{no_such_fact}}"
    with pytest.raises(KeyError):
        render_html(d)
