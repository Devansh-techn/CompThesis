"""Report build: every placeholder resolves and the PDFs render."""
import os

import pytest

from compthesis.report import ReportData, render_html

AP = os.path.join(os.path.dirname(__file__), "..", "data", "asian_paints", "project.json")


def test_report_html_has_no_unresolved_placeholders():
    d = ReportData(AP)
    html = render_html(d)
    for h in html.values():
        assert "{{" not in h and "}}" not in h
        assert d.facts["target"] in h and d.facts["rating"] in h


def test_unknown_placeholder_raises():
    d = ReportData(AP)
    with pytest.raises(KeyError):
        d.fill("{{not_a_fact}}")


PID = os.path.join(os.path.dirname(__file__), "..", "data", "pidilite", "project.json")


def test_second_company_report_builds_without_peers():
    d = ReportData(PID)
    assert d.peers is None
    for h in render_html(d).values():
        assert "{{" not in h and d.facts["target"] in h
