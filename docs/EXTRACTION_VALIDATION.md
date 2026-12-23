# Extraction validation on reports never hand-entered

The extractor was developed against Asian Paints and Pidilite (1,047 of 1,048 values match the hand transcription). It was then run on annual reports it had never seen. Failures were fixed only by generalising rules (label variants, numbering styles, units, continuation pages, whole-number figures, control characters, missing total-tax lines), never by company-specific code, and every change was re-checked against the hand-entered benchmark.

| Report | FY | Unit | Statement pages | Internal checks | Total assets (₹ cr) | Revenue (₹ cr) | PAT (₹ cr) | CFO (₹ cr) |
|---|---|---|---|---|---|---|---|---|
| [Dabur India (consolidated statements, FY2025)](https://www.dabur.com/digital-annual-reports/reports/dabur-consolidated-financials.pdf) | FY2025 | crore | BS p12; P&L p13; CF p14,p15 | 13/13 pass | 16,232.3 | 12,563.1 | 1,740.4 | 1,986.8 |
| [Britannia Industries (full annual report)](https://nsearchives.nseindia.com/annual_reports/AR_32044_BRITANNIA_2025_2026_A_8821120_16092026190351.pdf) | FY2026 | crore | BS p132L; P&L p132R; CF p133R,p134L | 13/13 pass | 9,731.9 | 19,151.6 | 2,537.0 | 2,611.6 |
| [Titan Company (full annual report, whole-crore figures)](https://www.titancompany.in/sites/default/files/2026-07/Titan%20AR%202026.pdf) | FY2026 | crore | BS p374; P&L p375; CF p377,p378 | 13/13 pass | 60,561.0 | 87,584.0 | 5,073.0 | 5,590.0 |
| [Birla NU (full annual report, ₹ lakh, loss-making)](https://nsearchives.nseindia.com/annual_reports/AR_29693_BIRLANU_2025_2026_A_15699480_10072026112946.pdf) | FY2026 | lakh → crore | BS p183; P&L p184; CF p185,p186 | 13/13 pass | 3,070.9 | 3,730.4 | -119.6 | 118.5 |
| [Balaji Phosphates (full annual report, ₹ lakh, statements over two pages)](https://nsearchives.nseindia.com/corporate/BALAJIPHOSPHATES_03092026211215_30TH_ANNUAL_REPORT.pdf) | FY2026 | lakh → crore | BS p180,p181; P&L p182,p183; CF p184 | 13/13 pass | 162.9 | 170.5 | 10.2 | 4.7 |
| [Pidilite (full 338-page annual report)](https://nsearchives.nseindia.com/corporate/Nisha_06072026180613_SEintimationAnnualReport2026final1.pdf) | FY2026 | crore | BS p263; P&L p264; CF p267,p268 | 13/13 pass | 15,432.9 | 14,600.8 | 2,470.7 | 2,828.4 |

Internal checks (13 per report): essential totals found; assets and equity + liabilities sum to their printed totals; PBT and PAT arithmetic; PAT = owners + NCI; CFO + CFI + CFF = net change in cash; each for both years.

**Not supported:**
* Marico's FY2025-26 annual report PDF does not contain the financial statements (published separately).
* Scanned (image-only) reports: the extractor reads the PDF text layer and has no OCR.
* Banks, NBFCs and insurers: different Schedule III formats need their own rules.

**Known gaps:** note-level items (overdrafts netted in cash, term deposits, acceptances, restricted balances) are never extracted; they are added by hand when a company is modelled.
