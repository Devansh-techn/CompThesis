# CompThesis methodology

Units: INR crore; per-share values in INR; shares in crore.

## 1. Standardised statements
`COGS` and `SG&A` exclude depreciation; D&A is a separate line. EBITDA = revenue - COGS - SG&A. EBIT = EBITDA - D&A.
PBT = EBIT + other income - interest. Net income = PBT - tax. Capex and dividends are positive outflows.
Net working capital = receivables + inventory + other current assets - payables - other current liabilities.
Debt = short-term + long-term borrowings + lease liabilities (Ind AS 116 leases are treated as debt;
right-of-use assets sit in net PP&E, and forecast capex should include right-of-use additions).
Cash follows the cash flow statement definition of cash equivalents (e.g. liquid mutual funds), gross of overdrafts,
which stay in short-term debt; the change in overdraft is booked in net borrowings so cash reconciles exactly.
Treasury investments (other investments, bank balances, term deposits > 12 months) are a separate non-operating asset.
Investments in associates, share of associates' profit, exceptional items and non-controlling interest are separate lines.

## 2. Forecast (per year, using opening balances so there is no circularity)
Revenue = prior x (1 + growth). When a segment build is supplied, growth is derived from it (Segments sheet):
segment net sales grow by (1 + volume) x (1 + price/mix) - 1 (decorative) or a direct growth rate (other businesses);
revenue from operations = total segment net sales x (1 + other operating revenue %). The base year is the last
reported segment split (MD&A), which reconciles to reported net sales. COGS, SG&A = % of revenue. Depreciation = rate x opening net PP&E.
Interest = rate x opening total debt (incl. leases). Other income = yield x opening (cash + treasury investments).
Share of associates held at the last actual; dividends from associates = share x payout driver (cash, in other
investing); the associates balance grows by share - dividends (the share is non-cash, removed from CFO).
NCI share of profit = NI x last actual NCI/NI; NCI balance grows by that x (1 - payout). Goodwill held flat
(depreciation applies to net PP&E excluding goodwill).
Exceptional items forecast at zero. Treasury investments, leases, other non-current items and NCI held flat. Tax = max(0, PBT) x tax rate.
Receivables = revenue x days / 365; inventory, payables = COGS x days / 365; other CA/CL = % revenue.
Net PP&E = opening + capex - depreciation. Long-term debt = opening + net borrowing (short-term held flat).
Dividends = max(0, NI) x payout. Equity = opening + NI - dividends. CFO = NI + D&A - share of associates - increase in NWC.
**Cash = opening cash + net cash flow from the cash flow statement** (not a plug), so "assets = liabilities + equity"
is a genuine test of the model.

## 3. DCF (three-stage)
Stage 1: explicit 5-year FCFF from the integrated model. Stage 2 (fade, `fade_years`, up to 15 live in Excel): growth
fades linearly from the final explicit-year revenue growth to terminal growth; return on new invested capital (RONIC)
fades linearly from the level implied by the final explicit year (growth / reinvestment rate, reinvestment rate =
1 - FCFF/NOPAT) to the terminal RONIC; NOPAT_s = NOPAT_(s-1) x (1 + g_s); FCFF_s = NOPAT_s x (1 - g_s / RONIC_s).
Stage 3: terminal value on NOPAT at the end of the fade (value-driver formula), discounted N + fade years.
With fade_years = 0 the model is two-stage.

FCFF = EBIT x (1 - tax) + D&A - capex - increase in NWC (tax on EBIT floored at zero). Other income excluded;
cash enters via the equity bridge. Valuation date = last actual balance sheet date.
WACC = We x Ke + Wd x Kd x (1 - t); Ke = Rf + beta x ERP; weights = market equity (price x shares) and book debt.
Terminal value: value-driver formula NOPAT_N x (1 + g) x (1 - g / RONIC) / (WACC - g) when a return on new
invested capital (RONIC) is given (terminal reinvestment = g / RONIC of NOPAT); otherwise Gordon on final FCFF,
FCFF_N x (1 + g) / (WACC - g). Terminal growth should not exceed the risk-free rate used in the cost of equity.
End-year discounting: FCFF_k / (1+WACC)^k, TV / (1+WACC)^N.
Mid-year: FCFF_k / (1+WACC)^(k-0.5), TV / (1+WACC)^(N-0.5).
EV = PV(FCFF) + PV(TV). Equity = EV - debt (incl. leases and acceptances) + cash + treasury investments
+ associates (book value, or dividend discount: next-year dividend from associates / (Ke - g))
- non-controlling interest (book) - other debt-like items (e.g. put-option liabilities). Value per share at FY end = equity / shares.
Roll-forward to the price date: value x (1 + Ke)^years - dividends per share paid since the FY end.
Exit-multiple TV (EV/EBITDA x EBITDA_N, discounted N years) is a cross-check only.
Rating: upside >= +15% BUY; <= -10% SELL; else HOLD (thresholds are inputs).
Rating compares the rolled-forward value with the current price.

## 4. Sensitivity and scenarios
Grid: value per share for WACC and terminal growth +/- 1.0 pp in 0.5 pp steps, around the used values.
Scenarios apply deltas to revenue growth (all years), COGS % (all years), WACC and terminal growth, then re-run the full
model. Defaults: Base (p=50%), Bull (+2pp growth, -1pp COGS, -0.5pp WACC; p=25%), Bear (-3pp growth, +1.5pp COGS,
+1.0pp WACC, -0.5pp terminal growth; p=25%). These are placeholders: the analyst should set them per company.

## 4b. Comparable companies
Listed peers' FY consolidated results as filed plus a current price: EV/EBITDA, EV/Sales, P/E (normalised owners'
profit: exceptional items added back at the statutory tax rate), P/B, EBITDA margin, ROE. Medians over included peers
(a peer with one-off distortions is shown but excluded). The subject's value at peer-median multiples uses today's
balance-sheet bridge. Peer 3-year betas give a beta cross-check (Blume-adjusted).

## 5. Market-implied checks and cross-checks
Live in the workbook: market EV/EBITDA and P/E (owners' profit), DCF EV/EBITDA, the terminal growth implied by the
current price is engine-computed (bisection on the full three-stage model), and a WACC x exit-multiple grid is live. Engine-computed (static,
flagged stale by a check when inputs change): revenue-growth x COGS grid (each cell a full model re-run), implied WACC,
implied 10-year revenue CAGR.

## 5b. Automatic warnings
Value beyond the explicit forecast (fade + terminal) > 75% of EV; final-year capex < depreciation; final-year growth < terminal growth; terminal growth > 6%;
terminal growth above the risk-free rate; RONIC below WACC; negative FCFF; negative cash or long-term debt in the
forecast or any scenario. Every check is wrapped so a broken formula counts as an ERROR.

## 6. Known simplifications
Segment build covers revenue only (margins are consolidated); NCI at book value; peers on trailing multiples only;
interest on opening balances; short-term debt and leases held flat; effective tax rate rather than a cash-tax schedule;
Ke not flexed with the scenario WACC delta (roll-forward and associates use base Ke). Each is a candidate for a later milestone.

## 7. Real-company data pipeline (example: data/asian_paints)
1. `reported.json`: every reported line transcribed verbatim from the audited consolidated statements, with the source
   report, statement and page for each year.
2. `mapping.json`: declarative map from reported lines to the standard schema plus tie-outs to every reported total
   (total assets, total equity & liabilities, total equity, EBITDA, PBT, PAT, owners' PAT, PAT attribution,
   CFO+CFI+CFF). The same spec drives the Python loader (any mismatch stops the run) and the Excel 'Reported' sheet,
   where the Model's actual columns are formulas on the as-filed cells.
3. The engine then re-validates: balance sheet balances, cash reconciles to the cash flow statement every year.
4. `project.json`: historical items + forecast drivers + valuation inputs, with a written reason for every assumption.

## 8. Validation
* 42 automated tests: hand-checkable maths, forecast integrity, and the workbook recalculated in LibreOffice matching
  the Python engine to 1e-9 on every model row, DCF output, sensitivity and exit grid, scenario sheet and implied metric.
* Internal review by a separate AI reviewer, not a third-party audit (Dec 2026): all 383 transcribed figures matched the filings; findings fixed in v0.3.
* Second internal review (v0.4): see data/asian_paints/VALUATION_NOTE.md.


## Extraction (v0.7)

`compthesis/extract.py` turns consolidated-statement PDFs into a draft `reported.json`:

1. **Text layer:** poppler `pdftotext -layout`, page by page; landscape spreads are split into halves.
2. **Statement detection:** a page (half) is a statement if a heading line, with spaces removed, reads "consolidated
   balance sheet / statement of profit and loss / statement of cash flows" and it carries at least 8 two-amount lines;
   continuation pages follow ("Contd.", "Continued").
3. **Line parsing:** a line is `label  [note]  current  prior`; amounts need two decimals; `(x)` is negative and `-` is
   zero. A numbers-only line takes its label from the line above.
4. **Label rules:** regular expressions per key, gated by section (non-current/current assets and liabilities; operating,
   investing and financing in the cash flow, which advance when each subtotal is read). Dividends paid lines are summed;
   long- and short-term borrowing lines are summed (proceeds and repayments).
5. **Normalisation:** exceptional items are re-signed as a charge from the difference between profit before exceptional
   items and PBT; lines not presented are written as explicit zeros and listed in the source note.
6. **Checks:** assets and equity + liabilities sum to their printed totals, PBT and PAT arithmetic, PAT = owners + NCI,
   CFO + CFI + CFF = net change in cash, for both years in each report.
7. **Benchmark:** `compthesis/extract_eval.py` compares every extracted value with the hand-transcribed files
   (Asian Paints and Pidilite, FY2022-FY2026): 1,047 of 1,048 match to ₹0.01 crore. A draft built from Pidilite's four
   PDFs with the default mapping reproduces the hand model's revenue, EBITDA, net income, cash, equity, CFO, capex, debt
   and total assets exactly.

Generalisation: on six reports never hand-entered, all 13 internal checks pass for each (docs/EXTRACTION_VALIDATION.md).
Units are detected from the statement header (lakh and million converted to crore); whole-number statements are
supported; a missing total-tax line is derived from its components; continuation pages are followed until the
statement's closing line.

Limits: text-layer PDFs only (no OCR for scanned reports); note-level reclassifications stay manual; the label rules
cover Ind AS Schedule III statements and need extending for banks and NBFCs.


## Banks (v0.8)

Residual income on standalone book value, `compthesis/bank.py`:

* **Forecast:** advances grow at a driver rate; other interest-earning assets keep their ratio to advances; fixed and
  other assets keep their share of total assets; deposits grow at their own rate; other liabilities keep their share;
  equity = opening + profit − dividends; borrowings balance the sheet (negative borrowings raise a warning).
  NII = NIM × average interest-earning assets; core other income = ratio × average assets; opex = cost-to-income ×
  total income; credit provisions = credit cost × average advances; tax on PBT.
* **Value:** BV0 (excluding investments in subsidiaries at cost) + Σ (PAT_t − Ke × BV_{t−1}) / (1 + Ke)^t +
  BV_N × [(ROE_LR − g)/(Ke − g) − 1] / (1 + Ke)^N, plus subsidiaries at attributable market value (book for unlisted)
  less a holding-company discount; rolled forward to the price date less dividends paid since.
* **Cross-checks:** price-implied long-run ROE (bisection), Ke × ROE sensitivity, P/B at price vs justified P/B.
* **Data rules:** statements must add up (balance sheet to its total, P&L to net profit); one-off gains, floating
  provisions and subsidiary dividends are excluded from the core ratios that drive the forecast.

## Every company, by rule (v0.17)

**What comes in.** Yearly results filed with the NSE since April 2021 (five years where they exist, consolidated where the group files them),
the latest half-year, daily closing prices for two years, the share count, and corporate actions. Filings before FY2023 have no balance sheet in this form, so
they serve only to measure growth. A year typed in the wrong unit (a power of ten away from the years around it, or from the share capital the exchange itself lists) is put right.
Nothing else is altered and nothing missing is estimated. A model needs two full years with balance sheets.

**Standard lines.** Materials, goods for resale, change in stock and other expenses are one cost line, staff the other. Totals less their parts give the lines that are
left over. Leases sit inside "other long-term financial liabilities" in this form, so all of that line counts as debt. Purchases typed on the
investment-property line count as capital spending only when the balance sheet has such property, because many companies put mutual funds there.
For Asian Paints and Pidilite the result equals the figures copied by hand from their annual reports, FY23 to FY26, on every line that does not need the notes
(`tests/test_universe.py`).

**Rules for companies valued on cash flow.** Each one is written beside the assumption on the page with the figures it used.

| Assumption | Rule |
|---|---|
| Sales growth | Halfway between growth over all years on file and last year's, 0% to 20%, moving halfway to 8% by year five |
| Limit on it | Never above what the company's own profit can fund: profit after tax on ₹1 of sales ÷ (plant and working capital that ₹1 needs − that profit), and never held below 3% |
| Costs | From last year's share of sales to the three-year average, over five years |
| Tax | From the average paid (15% to 35%) to 25.17% |
| Capital spending | At least what wears out, and what keeps working plant at its three-year average share of sales |
| Working capital | From last year's days to the three-year average, over five years |
| Debt | Held where it is; interest at the average rate, 5% to 14% |
| Beta | Two years of weekly returns against the Nifty 50, adjusted for splits and bonuses, 0.67 × beta + 0.33, 0.6 to 1.8; 1.0 with under a year of prices |
| Cost of capital | Riskless 5.42%, equity premium 7.08%, debt at 7% to 12%, market weights |
| Growth for ever | The lowest of 5%, the cost of capital less 4.5 points and year-five growth; at least 2% |
| Return on new money | Halfway between the after-tax return on capital in use and the cost of capital, at most 20%, at least 0.5 points above cost. The ten fade years start from what year five implies, but at most the return on capital in use now and at least the cost of capital: a company can stop investing |
| Minority holders | Their share of profit, applied to the value |

**Lenders and insurers.** Value = net worth + the worth today of each future year's profit above cost of equity × opening net worth, over five years, a ten-year fade and a steady state
(ROE − g) ÷ (Ke − g). The return starts at its average over up to three years (0% to 35%), moves a quarter of the way to the cost of equity in five years and half the way after fifteen.
Dividends follow the last twelve months, raised where net worth would otherwise grow by more than 20% a year. The result equals discounted dividends to nine digits. Life insurers get no value: theirs lies in embedded value, which these filings do not carry.

**What it is not.** The rules do not read. They give the company in the middle of the list well under its market price, so the page always shows
where a company stands among the others, not only against its own price. There is no Buy or Sell on any of them, in the page or in the workbook.

## The company in one minute (v0.18)

`compthesis/glance.py` puts every company, hand-made or by rule, into one common row a year and works the same four things out of it. All of them come
from reported figures. None is set by hand, and none changes the valuation.

**Four small charts.** Sales, net profit, cash left after new plants (cash from operations less capital spending), and debt against cash and investments.
A lender shows loans against deposits, net profit, net worth and return on average net worth instead. Older filings without a usable balance sheet still give
sales and profit; a yearly profit there is used only when it agrees with another line of the same filing, because some were typed wrong.

**Where each ₹100 goes.** All income of the year is 100: sales plus other income plus the share of associates' profit. Costs, interest, one-off charges and tax
are shares of it, and what is left is net profit. A credit (a tax refund, say) is counted as income, so no share is negative. The year beside it is the first one
whose lines are split the same way.

**Health checks.** Each is a yes or a no with one fixed rule, compared at the precision that is printed.

| Question | Passes when |
|---|---|
| Has it made a profit every year? | No year on file shows a loss |
| Does it keep more of each sale than it used to? | EBITDA margin is at least the average of the years before |
| Does its money earn more than investors ask for? | Operating profit after 25.17% tax ÷ (equity + debt) is at least the model's cost of capital |
| Does profit turn into cash? | Cash from operations ÷ net profit, all years added up, is at least 1 |
| Does the business pay for its own growth? | Cash from operations covers capital spending, all years added up |
| Can it pay its interest with ease? | Operating profit is at least 3 times interest |
| Could it clear its debt in a few years? | Debt and leases less cash and investments are at most 3 years of EBITDA |
| Can it meet the next year's bills? | Current assets are at least current liabilities |
| *Lenders:* Does it earn more than its owners ask for? | Return on average net worth is at least the model's cost of equity |
| Is that return better than it used to be? | It is at least the average of the years before |
| Do running costs eat less of its income than before? | Running costs ÷ income after interest are at most the average before |
| Is it setting aside less for bad loans? | Provisions ÷ loans are at most the average before |
| Are few of its loans bad? | Net bad loans are at most 1% of loans (banks that file them) |
| Is its cushion as thick as before? | Net worth ÷ total assets is at least the average before |
| *General insurers:* Do premiums cover claims and costs? | Claims, commission and running costs are at most the premium earned |

The answers are **not** added into a score. The questions do not weigh the same, and a total would hide which ones failed. A question whose figures were not
filed is left out.

**Sold in ten years.** The models never sell: they run on for ever. Many published valuations end with a sale at a multiple instead, and that one number often
decides the answer. For a sale at N times profit in year ten,

value of a share = worth today of the cash until then + N × (worth today of one times that year's profit)

both per share and after debt. Profit is operating profit after tax for a business (a multiple of the whole firm) and net profit for a lender. Reading the same
line backwards gives two multiples shown beside it: the one our own model amounts to, and the one today's price needs. For Asian Paints they are about 13 and 56,
and with everything else held, that difference is the whole distance between our value and the price.

## Checked against Screener and Alpha Spread (25 Dec 2026)

Sales, profit, interest, depreciation, cash flow, debt and net worth for 44 companies, five years each, were compared with Screener. Where they differ, it is one of these:

| Difference | Why | What we do |
|---|---|---|
| Net worth higher than Screener's | We include minority holders' share in the group's net worth; Screener shows the owners' part | Minority holders are taken off separately in the DCF bridge |
| Debt higher than Screener's | We add leases and other long-term dues (deferred spectrum payments, for example) to borrowings | Named as such on the page |
| A bank's profit lower than Screener's | We show the owners' part, after minority holders | Labelled "the owners' part" |
| Sales higher for ITC and a few others | We take revenue from operations as filed, before excise duty | Excise sits in costs, so cash and value are unchanged |
| Interest lower for L&T and Grasim | Their lending arms report interest inside costs | Those borrowings are no longer taken off the value a second time (below) |

**Fixed in v0.18**
- *Blank or wrong lines in the exchange's form*, corrected from the company's own published accounts in `data/universe/amend.json`, each with its reason and link, shown on the Filings tab: L&T FY25 (borrowings, equity, depreciation left blank), HDFC Bank FY25 (minority share taken off twice), ICICI Bank and SBI (minority holders inside reserves).
- *Restated years.* Coal India now counts government levies in sales from FY25, and Vedanta leaves out the businesses it is splitting off from FY26. The company's restated prior year is used, growth is measured only between years counted the same way, and the break is marked on the chart. The same rule finds any company whose sales drop a sold or discontinued business.
- *Wrong units.* A year filed in lakhs instead of crore is found when its share capital is off by exactly ten.
- *Minority profit typed as the whole profit* is no longer believed unless the balance sheet shows minority holders.
- *Lending arms.* Where loans given are over 15% of assets and the interest line is under 5% of borrowings, up to 85% of the loan book is not deducted as debt again.

Every workbook was recalculated in LibreOffice and agrees with the page to the paisa.

Alpha Spread's free pages show three values: TCS (theirs ₹2,745, ours ₹2,625), ITC (₹361 against ₹379) and Reliance (₹1,105 against ₹737). Their discount rates for eight large companies run from 10.5% to 12.4%; ours from 9.5% to 11.6%.

## US companies (Nasdaq and NYSE)

The 700 largest Nasdaq and NYSE companies in the SEC's list of tickers are covered (`tools/us`).

- **Figures.** Annual 10-K facts from the SEC's companyfacts files (US GAAP). Each is put on the line an Indian filing would use, so the same models run. When a later 10-K restates a year, the later figure is used, so years compare like for like.
- **Units.** US$ million, shares in millions. Price × shares is then in the same unit as the statements, just as rupees and crore are for India. Only the words around the figures change (`compthesis/money.py`).
- **Intangibles bought with other companies.** Their amortisation is set apart as a one-off and the intangibles sit with goodwill, so the rules do not plan to buy them again.
- **Leases.** Operating lease liabilities sit on the leases line, as in Indian filings.
- **Market.** Weekly prices from Yahoo Finance; beta against the S&P 500 over two years, moved a third of the way to 1. Shares from the cover of the latest SEC report, every class added up.
- **Rates.** Riskless rate: the ten-year Treasury, 4.98% on 18 December 2026. Equity risk premium: Damodaran's implied premium for the S&P 500, 4.62% on 1 December 2026. Tax: 25% (21% federal plus a typical state tax). Long-run growth 5%; growth for ever at most 4%, below the riskless rate.
- **Banks, insurers, REITs, brokers and asset managers** (by SEC industry code) go on the lender form and are valued on net worth and the return on it, like Indian lenders. Preferred shares are taken out of both profit and net worth, so the value is for common shareholders.
- **Share counts.** A cover count older than a year is not used: companies with several share classes report each apart, which the SEC's files leave out. Then the balance sheet count, the latest quarter's average after options, or profit over profit a share.
- **Foreign companies** (forms 20-F and 40-F, `tools/us/foreign.py`). IFRS or US GAAP figures in their own currency are put on the same lines, then turned into dollars at the latest rate, every year alike. What trades in New York is often a receipt (ADS) for several shares: the filing's cover says how many, and the share count is divided by it so value and price are for one receipt. A company is left without a value when the cover does not say, or when its share count and price give a P/E or P/B out of reason. Its latest year must also have ended within about fifteen months.
- **Not modelled.** Those foreign companies, the few whose share count cannot be read (Visa, Berkshire Hathaway), and those whose figures the rules cannot value. Their pages say why.

Rebuild: `python -m tools.us.fetch WORK 700`, then `python -m tools.us.build WORK`, then `python -m tools.us.values`.

## Companies whose results are filed only with BSE

BSE's files cannot be read automatically here. Their pages say so and link to Screener and BSE instead.

Four of the largest are built by hand from their own annual reports (`data/universe/annual.json`, made by `tools/hand`): MCX, Abbott India, Bayer CropScience and ELANTAS Beck India. Every subtotal is rebuilt from its lines and checked against the printed one before it is stored. Each year links to the report it came from.

- **Deposits.** Bank deposits of over a year count as investments.
- **Leases.** Right-of-use assets sit with plant.
- **MCX.** Money it holds for others is counted as debt: members' margins and deposits, the Core Settlement Guarantee Fund, and members' base capital. The cash behind it is not the shareholders'.

## Companies new to the NSE in 2026

They have filed no full year with the NSE yet, so there is no model. Where they have filed a half-year or a quarter, `tools/universe/interim.py` keeps that balance sheet, and the page shows net worth a share from it. Nothing is annualised. Companies that moved from BSE but still file their results there show only the reason. Every model builds itself from the first full year filed with the NSE, due by the end of May 2027.

## Prices

`.github/workflows/prices.yml` runs every weekday after the US close. It reads the NSE's daily file and Yahoo Finance and writes `data/live/prices.json`: price, 52-week range, and share count after splits and bonuses. It then rebuilds the index and pushes, and Vercel deploys. Results, rates and models are untouched.
