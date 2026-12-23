"""Extraction accuracy against the hand-transcribed statements (needs poppler's pdftotext)."""
import os
import shutil

import pytest

from compthesis.extract import extract, parse_amount, build_reported
from compthesis.extract_eval import benchmark
from compthesis.reported import load_reported, map_to_schema

ROOT = os.path.join(os.path.dirname(__file__), "..")
pytestmark = pytest.mark.skipif(shutil.which("pdftotext") is None, reason="poppler not installed")


HAVE_PDFS = all(any(f.endswith(".pdf") for f in os.listdir(os.path.join(ROOT, "data", c, "sources")))
                if os.path.isdir(os.path.join(ROOT, "data", c, "sources")) else False for c in ("pidilite", "asian_paints"))
needs_pdfs = pytest.mark.skipif(not HAVE_PDFS, reason="annual-report PDFs not downloaded (see data/SOURCES.md)")


def test_parse_amount():
    assert parse_amount("(1,234.50)") == -1234.5
    assert parse_amount("-") == 0.0
    assert parse_amount("0.00*") == 0.0
    assert parse_amount("12,382.99") == 12382.99


@needs_pdfs
def test_benchmark_matches_hand_transcription():
    res = benchmark([os.path.join(ROOT, "data", "pidilite"), os.path.join(ROOT, "data", "asian_paints")])
    rows = [x for r in res for x in r["rows"]]
    bad = [x for x in rows if not x["ok"]]
    assert len(rows) > 1000
    # the only known difference: Pidilite's FY2023 report combined lease principal and interest in one line,
    # which the FY2024 report later split; the hand file uses the later presentation.
    assert [(x["year"], x["key"]) for x in bad] == [(2023, "lease_principal_paid")]
    assert all(r["checks_ok"] for r in res)


@needs_pdfs
def test_draft_reproduces_hand_model_inputs():
    d = os.path.join(ROOT, "data", "pidilite")
    pdfs = sorted(os.path.join(d, "sources", f) for f in os.listdir(os.path.join(d, "sources")) if f.endswith(".pdf"))
    import json, tempfile
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, "draft.json")
        json.dump(build_reported(pdfs), open(p, "w"))
        draft, fails = map_to_schema(load_reported(p, os.path.join(ROOT, "compthesis", "templates", "default_mapping.json")))
    assert fails == []
    hand, _ = map_to_schema(load_reported(os.path.join(d, "reported.json"), os.path.join(d, "mapping.json")))
    # treasury investments differ only by the restricted bank balances the hand mapping reclassifies (a notes item)
    for k in ("revenue", "ebitda", "net_income", "cash", "equity", "cfo", "capex", "total_debt", "total_assets"):
        assert max(abs(a - b) for a, b in zip(draft.r[k], hand.r[k])) < 0.011, k
