"""Generate the SYNTHETIC demo company used for tests and the quick start.

DemoCo is NOT a real company. Numbers are invented but internally consistent
(balance sheet balances, cash flow reconciles) so the engine can be exercised end to end.
Real company data must come from filings (see docs/METHODOLOGY.md).
"""
import json, os

years = [2022, 2023, 2024, 2025]
rev = [1000.0, 1150.0, 1300.0, 1470.0]
cogs_pct = [0.55, 0.545, 0.54, 0.54]
sga_pct = [0.20, 0.20, 0.195, 0.195]
capex = [90.0, 105.0, 120.0, 135.0]
dep_rate = 0.09
tax_rate = 0.25
payout = 0.20
rec_days, inv_days, pay_days = 60, 70, 50
oca_pct, ocl_pct = 0.03, 0.05
borrow = [0.0, 20.0, 0.0, 10.0]

rows = {k: [] for k in [
    "revenue","cogs","sga","depreciation","other_income","interest_expense","tax_expense",
    "cash","receivables","inventory","other_current_assets","net_ppe","other_noncurrent_assets",
    "payables","other_current_liabilities","short_term_debt","long_term_debt","other_noncurrent_liabilities","equity",
    "cfo","capex","other_investing","net_borrowings","dividends_paid","other_financing"]}
r2 = lambda x: round(x, 1)

ppe, st, lt, onca, oncl = 500.0, 40.0, 160.0, 30.0, 20.0
equity = None; cash = None; nwc_prev = None
for i, y in enumerate(years):
    R = rev[i]; C = r2(R * cogs_pct[i]); S = r2(R * sga_pct[i])
    dep = r2(dep_rate * ppe) if i > 0 else 45.0
    oi = 6.0 + i; intr = r2(0.09 * (st + lt))
    ebit = R - C - S - dep
    pbt = ebit + oi - intr; tax = r2(tax_rate * pbt); ni = pbt - tax
    rec = r2(R * rec_days / 365); inv = r2(C * inv_days / 365); pay = r2(C * pay_days / 365)
    oca = r2(R * oca_pct); ocl = r2(R * ocl_pct)
    nwc = rec + inv + oca - pay - ocl
    cx = capex[i]
    div = r2(payout * ni)
    if i == 0:
        ppe_new = ppe  # opening balance given as FY22 closing
        lt_new = lt
        equity = 600.0
        # cash is the balancing figure for the first year
        cash = equity + pay + ocl + st + lt_new + oncl - (rec + inv + oca + ppe_new + onca)
        cfo = ni + dep - 0.0 + 0.0  # first-year CFO: no prior NWC; informational only
        nb = 0.0
    else:
        ppe_new = ppe + cx - dep
        nb = borrow[i]
        lt_new = lt + nb
        cfo = ni + dep - (nwc - nwc_prev)
        equity = equity + ni - div
        cash = cash + cfo - cx + nb - div
    for k, v in {
        "revenue": R, "cogs": C, "sga": S, "depreciation": dep, "other_income": oi, "interest_expense": intr,
        "tax_expense": tax, "cash": cash, "receivables": rec, "inventory": inv, "other_current_assets": oca,
        "net_ppe": ppe_new, "other_noncurrent_assets": onca, "payables": pay, "other_current_liabilities": ocl,
        "short_term_debt": st, "long_term_debt": lt_new, "other_noncurrent_liabilities": oncl, "equity": equity,
        "cfo": cfo, "capex": cx, "other_investing": 0.0, "net_borrowings": nb, "dividends_paid": div, "other_financing": 0.0,
    }.items():
        rows[k].append(v)
    ppe, lt, nwc_prev = ppe_new, lt_new, nwc

rows = {k: [round(x, 2) for x in v] for k, v in rows.items()}
# FY2022 has no prior year: set cfo/net_borrowings/dividends so first-year columns are informational
doc = {
    "company": {"name": "DemoCo Ltd (SYNTHETIC - not a real company)", "ticker": "DEMO", "currency": "INR",
                "unit": "crore", "source_notes": "Synthetic data for testing only."},
    "historical": {"years": years, "items": rows},
    "valuation": {"risk_free_rate": 0.070, "beta": 0.95, "equity_risk_premium": 0.065,
                  "pre_tax_cost_of_debt": 0.090, "terminal_growth": 0.050,
                  "price": 250.0, "shares": 10.0, "mid_year": False, "exit_multiple": 6.0},
}
out = os.path.join(os.path.dirname(__file__), "demo_company.json")
json.dump(doc, open(out, "w"), indent=2)
print("wrote", out)
