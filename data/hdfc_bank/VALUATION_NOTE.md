# HDFC Bank (NSE: HDFCBANK): CompThesis valuation (v0.9, first bank, residual-income engine)

Price ₹864.70 (NSE close, 22 Dec 2026) · Valuation date 31 Mar 2026, rolled forward to 22 Dec 2026 · INR crore · Standalone, Indian GAAP

## Result

| | Value / share | vs price |
|---|---|---|
| Base case (standalone bank RI + subsidiaries) | ₹610 | -29.4% |
| Cost of equity 1pp lower (11.71%) | ₹702 | -19% |
| Long-run ROE 18% instead of 15% | ₹751 | -13% |
| Both of the above | ₹871 | +1% |
| No holding-company discount on listed subsidiaries | ₹630 | -27% |

Rating under the model's rules (BUY ≥ +15%, SELL ≤ -10%): **SELL**. The price implies a long-run ROE of
**20.4%** (holding the 12.71% cost of equity and 5% growth), against 14.0-14.3% reported in FY25-FY26
(13.7-14.0% excluding one-offs), or a cost of equity of **10.5%** at the 15% long-run ROE. Within the sensitivity grid only a
lower cost of equity *and* a much higher long-run ROE together reach the price: **the SELL depends on the cost of equity.**
Terminal growth 6% / 4% gives ₹627 / ₹598. Base value is ₹610.63 (v0.9; ₹610.19 in v0.8 before the HDFC Life stake update).

## Peers and cost-of-equity cross-check (v0.10)

Consolidated FY26, prices 22 Dec 2026:

| Bank | P/B | P/E | ROE | Beta (3y weekly) | CAPM Ke | Ke implied by P/B |
|---|---|---|---|---|---|---|
| HDFC Bank | 2.27x | 17.5x | 13.7% | 1.05 | 12.8% | 8.8% |
| ICICI Bank | 3.19x | 21.4x | 16.0% | 1.02 | 12.6% | 8.4% |
| Kotak Mahindra Bank | 2.82x | 26.5x | 11.4% | 0.81 | 11.2% | 7.3% |
| Axis Bank | 2.02x | 16.3x | 13.2% | 1.13 | 13.4% | 9.1% |
| Peer median (ex HDFC) | 2.82x | 21.4x | 13.2% | 1.02 | 12.6% | 8.4% |

* At peer-median P/B HDFC Bank is worth ₹1,075 a share; at peer-median P/E ₹1,057 (+24% / +22% vs price).
  On relative value it is the second-cheapest of the four.
* CAPM puts the cost of equity at 11.2-13.4% across the group; our 12.71% is in the middle (re-run beta 1.05 gives
  12.83%; peer median 12.63%). Market P/Bs imply 7.3-9.1% if today's ROEs persist.
* Conclusion: the SELL is an absolute call. It holds if bank equity should earn a CAPM-style 12-13%; the market is
  pricing the whole group on much lower required returns or much higher future ROEs.
* Data: HDFC Bank and ICICI profit attributable to the group from their filings; Kotak and Axis consolidated
  profit and all consolidated net worth except HDFC Bank's compiled by Screener. See `peers.json` for every source.

## Why a separate engine

For a bank, deposits and borrowings are the raw material of the business, so free cash flow to the firm and WACC do
not apply. The bank is valued on equity: book value plus the present value of profit earned above the cost of equity
(residual income), with a terminal premium from the justified price-to-book ratio (ROE − g)/(Ke − g).

* **Cost of equity:** 12.71% = 5.42% riskless rate + 1.03 beta (own 3-year regression of Friday-close weekly
  returns vs the Nifty 50, Blume-adjusted; Wednesday closes give 1.10-1.14) × 7.08% equity risk premium.
* **Build:** book value at March 2026 excluding subsidiaries at cost ₹549,552 cr + PV of residual income FY27-FY31
  ₹59,152 cr + PV of terminal premium ₹151,820 cr = bank equity ₹760,524 cr, rolled forward to December.
* **Subsidiaries (sum of the parts):** HDFC Life, HDFC AMC and HDB Financial at December 2026 market value × stake,
  less a 20% holding-company discount (₹124,522 cr); unlisted ones (HDFC ERGO, HDFC Securities, others) at
  attributable book without a further discount. Total ₹131,621 cr (≈₹85 per share), added at today's prices,
  not rolled forward. Their dividends and cost are removed from the bank's earnings and book value.
* Standalone bank P/B at today's price (subsidiaries stripped out): 2.19x vs a justified 1.30x.

## Data

* Standalone statements FY2024-FY2026 from the FY2025 and FY2026 annual reports; every line verified by the audit;
  provisions split into tax, NPA, standard-asset and floating provisions (note 18.5 / 19.5).
* **Post-merger years only:** the merger with HDFC Ltd took effect on 1 July 2023, so FY24 has nine merged months.
* **One-offs removed from the core trend:** HDB Financial IPO gain ₹9,179 cr (FY26), HDFC Credila sale gain ₹7,341 cr
  (FY24), floating provisions ₹9,000 cr (FY26) and ₹10,900 cr (FY24), and subsidiary dividends.
* **Q2 FY27 evidence** (standalone, results of 17 Oct 2026 as reported by Finology Ticker and PSU Connect): advances
  +16.3%, deposits +18.8%, NIM 3.32% on interest-earning assets, cost-to-income 39.1% (includes treasury gains), credit
  cost 0.44%, GNPA 1.11%, CET1 17.1%.

## Forecast (FY27E-FY31E)

* Net profit ₹78,030 cr → ₹132,775 cr; ROE 13.2% → 14.8%; NIM 3.30% → 3.35%.
* Advances growth 15% easing to 12%; deposits 17% easing to 13% (borrowings fall from 11.2% to 7.6% of assets);
  core cost-to-income 40.4% → 39.0%; credit cost 0.50%; tax 25.2%; payout 27%.

## Reviews (23 Dec 2026)

Both reviews were done by a separate AI reviewer working from the source documents; they are internal reviews,
not third-party audits.

**First review (model)**

* **Clean:** every balance-sheet, P&L and note figure matched the reports; the engine reproduced independently
  (₹634.05 before fixes); stakes, share counts, prices, dividend and dates verified.
* **Fixed:** listed subsidiaries were being rolled forward although already at December prices (−₹8/share);
  cost-to-income now uses the same core basis as history (−₹13); the NIM rise is now modest and backed by borrowings
  falling as a share of assets; FY24 Credila gain and subsidiary dividends added; unlisted subsidiaries no longer
  double-discounted; small omitted subsidiaries added; tax and payout notes corrected; beta weekday sensitivity
  disclosed; API cache now refreshes when reported data change.

**Second review (workbook and report)**

* **Clean:** every FY24-FY26 line re-read from the reports and matched to ₹0.01 cr; value reproduced independently;
  recalculated workbook equals the engine with all checks passing; report ratios, returns and facts verified.
* **Fixed:** sensitivity note contradicted the grid; "only Ke and ROE together reach the price" now scoped to the grid
  (20.4% ROE alone also reaches it); implied cost of equity (10.5%) and growth sensitivity added and the SELL's
  dependence on Ke stated; "better than its best years" replaced by FY19-FY23 16-17%; unsupported "credit costs are
  the smallest driver" removed; NIM bases labelled; EPS basis noted; HDFC Life stake 50.21% → 50.54% after the
  16 Jun 2026 preferential issue (+₹0.44/share); "independently audited" wording replaced.
* **Disclosed, not changed:** unlisted subsidiaries at 1.0x book (conservative, roughly ₹10-15/share); the cost of
  investment in subsidiaries still earns NIM in the forecast (~₹2-3/share); Q2 FY27 PAT ₹19,510 cr per most
  coverage, one outlet reports ₹19,609.96 cr.

## Caveats

* Capital adequacy is not modelled (risk-weighted assets are not projected); equity/assets stays near 12% and CET1
  was 17.1% at September 2026.
* HDB Financial's share count (~82.67 cr) is derived from the IPO note, not confirmed from its filings.
