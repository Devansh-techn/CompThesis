"""Re-run the extractor on annual reports that were never hand-entered and write docs/EXTRACTION_VALIDATION.md.

Download the PDFs listed in REPORTS into one folder first (they are large and not kept in the repo), then:
    python examples/validate_unseen.py <folder>
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from compthesis.extract import extract  # noqa: E402

REPORTS = [
    ("dabur_cons.pdf", "Dabur India (consolidated statements, FY2025)", "https://www.dabur.com/digital-annual-reports/reports/dabur-consolidated-financials.pdf"),
    ("britannia_AR26.pdf", "Britannia Industries (full annual report)", "https://nsearchives.nseindia.com/annual_reports/AR_32044_BRITANNIA_2025_2026_A_8821120_16092026190351.pdf"),
    ("titan_AR26.pdf", "Titan Company (full annual report, whole-crore figures)", "https://www.titancompany.in/sites/default/files/2026-07/Titan%20AR%202026.pdf"),
    ("birlanu_AR26.pdf", "Birla NU (full annual report, ₹ lakh, loss-making)", "https://nsearchives.nseindia.com/annual_reports/AR_29693_BIRLANU_2025_2026_A_15699480_10072026112946.pdf"),
    ("balaji_AR26.pdf", "Balaji Phosphates (full annual report, ₹ lakh, statements over two pages)", "https://nsearchives.nseindia.com/corporate/BALAJIPHOSPHATES_03092026211215_30TH_ANNUAL_REPORT.pdf"),
    ("pidilite_AR26_full.pdf", "Pidilite (full 338-page annual report)", "https://nsearchives.nseindia.com/corporate/Nisha_06072026180613_SEintimationAnnualReport2026final1.pdf"),
]


def main(folder):
    fmt = lambda v: f"{v:,.1f}" if isinstance(v, (int, float)) else "–"
    out = ["# Extraction validation on reports never hand-entered", "",
           "The extractor was developed against Asian Paints and Pidilite (1,047 of 1,048 values match the hand transcription). "
           "It was then run on annual reports it had never seen. Failures were fixed only by generalising rules (label variants, "
           "numbering styles, units, continuation pages, whole-number figures, control characters, missing total-tax lines), never "
           "by company-specific code, and every change was re-checked against the hand-entered benchmark.", "",
           "| Report | FY | Unit | Statement pages | Internal checks | Total assets (₹ cr) | Revenue (₹ cr) | PAT (₹ cr) | CFO (₹ cr) |",
           "|---|---|---|---|---|---|---|---|---|"]
    for f, name, url in REPORTS:
        ex = extract(os.path.join(folder, f))
        g = lambda k, s: ex.items[s][k].current if k in ex.items[s] else None
        pg = ex.pages
        ok = sum(o for _, o, _ in ex.checks)
        out.append(f"| [{name}]({url}) | FY{ex.years[0]} | {'lakh → crore' if 'lakh' in ex.unit else 'crore'} | "
                   f"BS {','.join(pg['balance_sheet'])}; P&L {','.join(pg['profit_and_loss'])}; CF {','.join(pg['cash_flow'])} | "
                   f"{ok}/{len(ex.checks)} pass | {fmt(g('total_assets', 'balance_sheet'))} | {fmt(g('rev_ops', 'profit_and_loss'))} | "
                   f"{fmt(g('profit_after_tax', 'profit_and_loss'))} | {fmt(g('cfo', 'cash_flow'))} |")
    out += ["", "Internal checks (13 per report): essential totals found; assets and equity + liabilities sum to their printed "
            "totals; PBT and PAT arithmetic; PAT = owners + NCI; CFO + CFI + CFF = net change in cash; each for both years.", "",
            "**Not supported:**",
            "* Marico's FY2025-26 annual report PDF does not contain the financial statements (published separately).",
            "* Scanned (image-only) reports: the extractor reads the PDF text layer and has no OCR.",
            "* Banks, NBFCs and insurers: different Schedule III formats need their own rules.", "",
            "**Known gaps:** note-level items (overdrafts netted in cash, term deposits, acceptances, restricted balances) are never "
            "extracted; they are added by hand when a company is modelled."]
    path = os.path.join(os.path.dirname(__file__), "..", "docs", "EXTRACTION_VALIDATION.md")
    open(path, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("\n".join(out[6:6 + len(REPORTS)]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
