# Pidilite Industries (NSE: PIDILITIND): CompThesis valuation (second company, checked by a separate AI reviewer)

Price ₹1,580.50 (NSE close, 22 Dec 2026) · Valuation date 31 Mar 2026, rolled forward to 22 Dec 2026 · INR crore

## Result

| Method | Value / share | vs price |
|---|---|---|
| Three-stage DCF, base | ₹596 | -62.3% |
| DCF bull (+2pp growth, -1pp COGS, -0.5pp WACC) | ₹770 | -51.3% |
| DCF bear (-3pp growth, +1.5pp COGS, +1pp WACC, -0.5pp g) | ₹394 | -75.0% |
| DCF probability-weighted (50/25/25) | ₹589 | -62.7% |
| Exit at today's 45x EV/EBITDA (circular cross-check) | ₹2,021 | +28% |

Rating under the model's rules (BUY ≥ +15%, SELL ≤ -10%): **SELL**.

* **Cost of capital:** cost of equity 11.79% (rupee riskless rate 5.42% + 0.90 × 7.08% ERP). WACC 11.78%. Beta 0.90 is our own 3-year weekly regression against the Nifty 50, Blume-adjusted (2-year 0.92, 5-year 0.94).
* **DCF structure:** 5 explicit years, a 10-year fade (growth 11.3% to 5.0%, return on new capital ~61% to 20%), then a value-driver terminal value.
* **Value split:** EV ₹53,143 cr; equity ₹57,153 cr. Value beyond FY31 is 80% of EV; terminal value alone 43%.
* **Bridge:** associates at book (₹166 cr); NCI at book (₹216 cr; at a market-consistent ~₹507 cr the value would be ~₹3/share lower); ₹2 cr subsidiary purchase liability; 101.99 cr diluted shares.
* **No peer multiples:** there is no close listed adhesives peer in India. The reverse DCF is the cross-check.
* **Robustness (audit):** return on new capital 40% gives ~₹652, 60% ~₹672; a 15-year fade ~₹650; RONIC 40% with 6% terminal growth ~₹713. SELL holds; the gap is the cost of capital (11.8% vs the 7.6% the price implies).

## What the price implies (same model)

To justify ₹1,580.50, one of these must hold:
* WACC of **7.6%** (vs 11.78%), or
* terminal growth of **10.6%** forever, with the reinvestment that growth needs, or
* revenue CAGR of **~21% for 10 years**, then the fade (FY22-FY26 actual: 10.1%).

## Forecast (FY27E-FY31E)

* **Revenue** ₹17,501 cr → ₹27,889 cr, built by segment:
  * **Consumer & Bazaar:** volume 11% fading to 9.5%; price/mix 8.5% in FY27, 3% in FY28, then 2%.
  * **B2B:** 18% in FY27, then 10-12%. **Others:** 5%.
* **EBITDA margin** 22.5% → 24.5% (FY26 actual 24.1%).
* **Owners' PAT** ₹2,791 cr → ₹4,929 cr.

## What the second company proved

* The valuation engine, schema and Excel export ran on Pidilite with **no code changes**. Only a new `reported.json`,
  `mapping.json`, `project.json`, market data and report content were needed. The report generator was then
  generalised so company-specific text, facts, peers and sources live in `report_content.json`.
* All 5 years tie out to the reported totals and cash reconciles every year, including the overdrafts netted in the
  cash flow statement.
* The Excel workbook recalculates to the Python value (₹596.31); checks: PASS WITH WARNINGS (value
  beyond the forecast > 75% of EV).

## Internal review by a separate AI reviewer, not a third-party audit (23 Dec 2026)

* **Clean:** every transcribed number matched the filings; segment history, notes, valuation inputs, report facts and
  the Excel recalculation verified; independent DCF ₹597.99 vs model ₹598.02 (before the fixes below).
* **Fixed:** report methodology and rating text no longer mention peers, EBITDA tie-outs or audits that do not apply;
  chart source corrected to Note 46; restricted bank balances moved out of treasury investments; associate payout set
  to nil (associates are loss-making); revenue driver list synced to the segment build; ERP and cost-of-debt notes
  corrected; B2B FY27 growth trimmed to 18% (consolidated net vs standalone measure); NCI-at-book effect disclosed;
  FY22 lease-interest presentation documented; two claims narrowed to what the annual report says.

## Open items and caveats

* H1 FY27 figures are **standalone** and come from secondary reports of the results and earnings call (Investywise,
  Sovrenn); the filing itself was not archived and consolidated H1 figures were not available. They drive FY27 only.
* Non-current investments (~₹264 cr) are mostly strategic start-up stakes, carried at book in treasury investments.
* Earlier associate dividends (FY22-FY23) sit inside operating cash flow in the filings.
