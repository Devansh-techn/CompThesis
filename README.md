# CompThesis

Equity research for Indian listed companies: annual reports in, an auditable financial model and valuation out, with
a formula-driven Excel workbook, a PDF research report and a web app on top.

![The landing page: a reader puts their own price on Asian Paints](docs/screenshot.png)

| Company | Method | Price (22 Dec 2026) | Fair value | Rating |
|---|---|---|---|---|
| Asian Paints | Three-stage FCFF DCF | ₹2,485.00 | ₹886 | SELL |
| Pidilite Industries | Three-stage FCFF DCF | ₹1,580.50 | ₹596 | SELL |
| HDFC Bank | Residual income + sum of the parts | ₹864.70 | ₹611 | SELL |

All three ratings come from an absolute valuation with a CAPM cost of equity, and they are sensitive to it. HDFC Bank,
for example, looks cheap against peer banks on P/B and P/E; its report sets out both views.

* **Traceable:** historical figures are transcribed from the annual reports and must add up to the reported totals, or the run stops.
* **One engine:** the workbook, the report and the web app take their numbers from the same Python run, and the tests
  recalculate the workbooks in LibreOffice to confirm they agree.
* **AI is optional and never calculates:** a local model can word the analyst flags, nothing more.

*Educational use only. Not investment advice; the author is not a SEBI-registered adviser or research analyst.*

## Quick start

```bash
pip install -r requirements.txt    # Python 3.10+
python -m compthesis run examples/demo_company.json --out out
python -m pytest tests -q          # 93 tests; those needing LibreOffice or the source PDFs skip if absent
```

Research report (full PDF + one-page summary), built from the same engine run as the workbook:

```bash
pip install jinja2 matplotlib playwright   # uses headless Chromium
python -m compthesis report data/asian_paints/project.json --out out
```

Narrative lives in `data/<company>/report_content.json` and pulls every figure from the model through
`{{placeholders}}`; an unknown placeholder stops the build. The author field in `project.json` (`report.author`)
is per user; when empty the cover reads "Prepared with CompThesis".

`examples/demo_company.json` is **synthetic** (DemoCo). It exists to exercise the engine; it is not a real company.

First real company: **Asian Paints** (`data/asian_paints/`), FY2022–FY2026 consolidated, sourced line by line from the
annual reports. Run `python -m compthesis run data/asian_paints/project.json` (historicals are built from
`reported.json` via `mapping.json` and must tie out to every reported total).

Second company: **Pidilite Industries** (`data/pidilite/`), built with the same engine and no code changes, to prove
the template. A new company needs `reported.json` (transcribed statements), `mapping.json` (line items to schema),
`project.json` (drivers, valuation inputs, optional segments and peers), `market/` (prices, shareholding) and
`report_content.json` (narrative with `{{placeholders}}`).

## Web app (FastAPI + React/Vite)

```bash
pip install -r requirements.txt
uvicorn api.app:app --port 8000          # serves the API and the built dashboard at http://127.0.0.1:8000
# frontend development (hot reload, proxies /api to :8000):
cd web && npm install && npm run dev      # http://localhost:5173
```

**Before the sign-in** there is one public page, the landing page. Its first screen is one price scale, edge to edge
(`web/src/Opening.tsx`): the headline ends at the price it names, a visitor drags a line to the price they would pay for
Asian Paints, and a sheet of ledger paper slides in as far as our value. They then scroll through the working: figures leave the annual report, become a forecast, cash flows, today's
money and finally one share held against the price. Below it, a map of 289 model runs shows what someone would have to
believe for the price to be fair. Every figure comes from `compthesis/landing.py`, which runs the same engine.
With reduced motion switched on, the same story is shown as still pictures.

**Accounts** use Supabase Auth (email and password, Google when it is switched on, password reset). Passwords go from the
browser to Supabase and never reach this server, which checks the token and keeps it in an HttpOnly cookie
(`api/accounts.py`). Visitors can also look around without an account: they can read and
change every model, but files and uploads need an account. Every route is either listed as open or guarded, and a test
fails if a new one is neither. Set `SUPABASE_URL` and
`SUPABASE_KEY` (the publishable key) to switch accounts on. Without them, as on your own computer, the app is open.

The site is laid out as the chain of models, in the order they run, and every one of them is live:

* **Home:** every company's value as a share of its price, then each model's question and today's answer for the company you pick.
* **Models:** what each model does, its formula, what goes in, where it stops, and what it says for each company.
* **Company workspace**, one tab per group of models:

  | Tab | Shows | You can change |
  |---|---|---|
  | Overview | The ten models with their answers, thesis, what the price needs, risks, downloads | |
  | Filings | Every reported line with its source page and the standard line it goes into | |
  | Analysis | Ratios for reported and forecast years, unusual movements | |
  | Forecast | Revenue build by business and every yearly driver with its reason | Every driver, year by year |
  | Statements | Income statement, balance sheet and cash flow, five reported and five forecast years (a bank: three reported) | |
  | Valuation | Cost of capital, cash flows or residual income, terminal value, bridge to one share | Every valuation input |
  | Scenarios | Bear, base and bull, sensitivity tables, reverse valuation | Six sliders |
  | Peers | Rivals' multiples and the value they imply | |
  | Checks | Every model check, how the rating is set, what the model leaves out | |

  Figures in blue are inputs, as in the workbook. Changing one re-runs every model through the same Python engine, and the
  change follows you across the tabs until you undo it. Nothing is saved.
* **Read a filing:** upload a statements PDF or full annual report; see every extracted line with its page and
  label, and the 13 internal checks.

Design: the colours come from an accountant's ledger pad: green cloth, pale green paper for forecast years, black figures, red for minus, and blue for whatever the reader changes, as in the Excel model. Every colour is in `web/src/theme.css` (the PDF reports take theirs from `compthesis/report_charts.py`); charts and motion are hand-written SVG (`web/src/charts.tsx`, `rule.tsx`, `Opening.tsx`, `StoryStage.tsx`, `Field.tsx`, `motion.ts`); fonts
(Tiro Devanagari Hindi, Anek Latin) are bundled, so the page loads nothing from other sites.

API: `GET /api/companies`, `GET /api/companies/{id}` (every model for one company), `POST /api/companies/{id}/case` with
`{"levers": {}, "drivers": {}, "inputs": {}}` (the same models with your assumptions; refused with a reason if they make no sense),
`GET /api/companies/{id}/files/{model|report|onepager|cover}`, `GET /api/companies/{id}/commentary` (local AI), `POST /api/extract`.
All of it comes from `compthesis/workspace.py`, which only arranges what the engine computes.

### Hosting

`vercel.json` and `pyproject.toml` hold everything Vercel needs: import the repository, change nothing, deploy. The function
runs in Mumbai (`bom1`). `public/` (built by `web/`, committed) is served by Vercel's own network, and `api/page.html` by the
app, which fills in the site's address for link previews. PDF upload and the local-AI button switch themselves off there.
To check a change the way Vercel will build it: `npx vercel build`.

`Dockerfile` and `render.yaml` do the same as one container on Render or anywhere else (`COMPTHESIS_PUBLIC=1`).

After changing anything in `web/`, run `cd web && npm run build` and commit `public/` and `api/page.html`. After changing the
design, the colours or a published price, retake the pictures first: `python web/scripts/shots.py`.

For accounts, create a Supabase project, set `SUPABASE_URL` and `SUPABASE_KEY` (the publishable key) on the host, and in
Supabase > Authentication > URL Configuration set the site's address as Site URL and as a redirect URL. Supabase's built-in
email sender is for testing only; connect your own SMTP before opening sign-up to others.

## Banks (residual-income engine)

`compthesis/bank.py` values lenders on equity: book value plus the present value of profit above the cost of equity,
a terminal premium from the justified P/B (ROE − g)/(Ke − g), and listed subsidiaries at market value less a
holding-company discount. First bank: **HDFC Bank** (`data/hdfc_bank/`, standalone, post-merger FY24-FY26; one-off IPO
gain, floating provisions and subsidiary dividends removed from the core trend). It appears in the web app with its
own view (what-if panel for cost of equity, long-run ROE, growth, margin and credit cost; book-to-value build, sum of the
parts, bank financials, Ke × ROE sensitivity, peers, assumptions).

The same CLI commands work for banks (the project's `company.engine` is `"bank"`):

```bash
python -m compthesis run data/hdfc_bank/project.json --out out      # value + formula-driven Excel workbook
python -m compthesis report data/hdfc_bank/project.json --out out   # 7-page report + one-pager (PDF)
```

The bank workbook (`compthesis/bank_excel.py`) has Reported → Assumptions → Model → Valuation → Sens → Peers → Checks sheets.
Every forecast, residual-income, sum-of-the-parts and sensitivity cell is a formula; recalculated in LibreOffice it
equals the Python engine (`tests/test_bank_excel.py`). The report (`compthesis/bank_report.py`) takes every number
from the same model run.

Peer banks (`data/hdfc_bank/peers.json`, `compthesis/bank_peers.py`): ICICI, Kotak and Axis on consolidated FY26
P/B, P/E and ROE; HDFC Bank's value at peer-median multiples; and a cost-of-equity cross-check (CAPM Ke from each
bank's own 3-year weekly beta, reproducible from the Yahoo price files in `market/peers/`, against the Ke each bank's
P/B implies). They appear in the report (section 7), the workbook's Peers sheet and the web app.

## Analyst flags and local-AI commentary

`compthesis/commentary.py` scans the historical statements for movements an analyst would ask about (growth swings,
margin shifts of 150+ bps, working-capital days moving 10+ days, cash conversion, capex spikes, reliance on other
income, exceptional items, tax-rate swings, leverage changes). Every flag carries its figures. Optionally a **local**
model served by Ollama (free, on your machine; `OLLAMA_HOST`, default `http://127.0.0.1:11434`) words the flags into a
paragraph. It never calculates: if its text contains any number that is not in the flags, the text is discarded and
the rule-based summary is shown. In the web app: Analysis tab, "Unusual movements", "Reword with local AI".

## Annual-report extraction

The annual-report PDFs are not in this repository; `data/SOURCES.md` lists where to download them.

```bash
python -m compthesis extract data/pidilite/sources/*.pdf --company "Pidilite Industries Limited" --out reported_draft.json
python -m compthesis benchmark-extract data/asian_paints data/pidilite
```

Rule-based and deterministic (no AI): finds the consolidated balance sheet, P&L and cash flow statement in each PDF
(two-page spreads and letter-spaced headings handled), reads current and prior year for every line, maps labels to
reported keys with section-aware rules, and checks that assets and liabilities sum to their totals, PBT/PAT arithmetic
holds and CFO + CFI + CFF equals the net change in cash. Each year comes from the most recent report presenting it.
Against the 10 hand-transcribed company-years it matches **1,047 of 1,048 values** (the one difference is a line a later
report re-presented). On six reports it had never seen (Dabur, Britannia, Titan, Birla NU, Balaji Phosphates and
Pidilite's full annual report; crore and lakh units, whole-number and two-decimal formats) every internal check passes;
see `docs/EXTRACTION_VALIDATION.md`. Note-level items (overdrafts netted in cash, term deposits, acceptances, restricted balances) are
not extracted; `compthesis/templates/default_mapping.json` gives a first-cut mapping with a flagged reconciling term.

## Input format

One JSON file per company: `company`, `historical` (years + 25 standardised line items), optional `drivers`
(forecast assumptions, 5 values each) and `valuation` (WACC inputs, terminal growth, price, shares).
See `compthesis/schema.py` for the item list and sign conventions. Rules enforced:

* Missing or null historical items are **rejected**, never estimated.
* Balance sheet must balance and cash change must reconcile to the cash flow statement (tolerance 0.5 crore) or the run stops.
* If `drivers` is omitted the engine derives mechanical defaults from history and says so loudly. Review them.

## Layout

| Path | Purpose |
|---|---|
| `compthesis/schema.py` | line items, loader, validation |
| `compthesis/ratios.py` | historical drivers and ratio set |
| `compthesis/forecast.py` | three-statement forecast, default drivers |
| `compthesis/valuation.py` | WACC, FCFF DCF, terminal value, sensitivity, scenarios, rating |
| `compthesis/excel.py` | live-formula workbook export |
| `tests/` | hand-checkable unit tests + Excel-vs-Python reconciliation |
| `docs/METHODOLOGY.md` | every formula and convention |

## The Excel model

Sheets: Cover, Assumptions, Model, DCF (three-stage), Scenarios, Ratios, Segments, Comps, Reported, Sens,
Scn_Base/Bull/Bear, Checks.
Blue = input, green = link to as-filed figures, black = formula. Change any blue cell and the forecast, DCF,
scenarios, sensitivity grids and market-implied checks recalculate. `Assumptions!C3` flips the Model/DCF view
between Base/Bull/Bear; the Scenarios sheet shows all three live with the probability-weighted value. Every
forecast driver and valuation input has its written basis beside it. The test suite recalculates the workbook in
LibreOffice and asserts it equals the Python engine to 1e-9.

## Not built yet (next milestones)

(Done since v0.1: real-company pipeline, segment build, three-stage DCF, comparable companies, live scenarios,
equity research report and one-pager, second company (Pidilite), annual-report extraction, web app, analyst flags
with optional local-AI wording, bank engine (HDFC Bank) with Excel workbook, report and one-pager.)

Tuning the local-model prompt on your Ollama model, NBFCs and insurers, full models for peers,
OCR for scanned reports, saving what-if cases from the web app.
