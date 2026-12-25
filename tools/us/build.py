"""Step 2 for US companies. Each company's 10-K figures (SEC companyfacts, US GAAP) are put on the same lines the Indian
filings use, so one pipeline models both. Amounts are in US$ million and shares in millions, which keeps
price x shares in the same unit as the statements, exactly as rupees and crore do for India.

Only annual figures from 10-K reports are used. When a later 10-K restates a year, the later figure wins, so the years
compare like for like. US banks, insurers, REITs and funds are kept with no model, as their accounts need their own.

    python -m tools.us.build WORKDIR      writes data/us/*.json.gz
"""
import collections
import datetime as dt
import gzip
import json
import math
import os
import sys
import zipfile

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "us")
SHARDS = 16
M = 1e6

# first tag with a figure for the year wins
REV = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
       "SalesRevenueGoodsNet", "RevenuesNetOfInterestExpense", "RegulatedAndUnregulatedOperatingRevenue"]      # the last: utilities such as DTE and Xcel
COGS = ["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold", "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization", "CostOfServices"]
OPINC = ["OperatingIncomeLoss"]
COSTS = ["CostsAndExpenses", "OperatingCostsAndExpenses"]
DEP = ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "DepreciationAmortizationAndAccretionNet", "DepreciationAmortizationAndOther",
       "DepreciationDepletionAndAmortizationPropertyPlantAndEquipment", "UtilitiesOperatingExpenseDepreciationAndAmortization"]
DEP_PARTS = (["Depreciation", "DepreciationNonproduction"], ["AmortizationOfIntangibleAssets"])
DEP_LAST = ["CostOfGoodsAndServicesSoldDepreciationAndAmortization", "DepletionOfOilAndGasProperties"]     # PSEG and MPLX file it only within cost of sales; Viper as depletion
AMORT = ["AmortizationOfIntangibleAssets", "AmortizationOfAcquiredIntangibleAssets"]
INT = ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt", "InterestAndDebtExpense", "InterestExpenseOperating",
       "InterestPaidNet", "InterestPaid"]                # some stopped showing the charge; the cash paid stands in
TAX = ["IncomeTaxExpenseBenefit"]
ASSOC = ["IncomeLossFromEquityMethodInvestments"]
NET = ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"]     # Booking types only the second from FY25
WHOLE = ["ProfitLoss"]
NCI = ["NetIncomeLossAttributableToNoncontrollingInterest", "MinorityInterestInNetIncomeLossOfConsolidatedEntities"]
DISC = ["IncomeLossFromDiscontinuedOperationsNetOfTax", "IncomeLossFromDiscontinuedOperationsNetOfTaxAttributableToReportingEntity"]
STAFF = ["LaborAndRelatedExpense"]
CFO = ["NetCashProvidedByUsedInOperatingActivities"]
CFI = ["NetCashProvidedByUsedInInvestingActivities"]
CFF = ["NetCashProvidedByUsedInFinancingActivities"]
CAPEX = ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"]
SOFT = ["PaymentsToAcquireIntangibleAssets", "PaymentsToDevelopSoftware"]
DIV = ["PaymentsOfDividends", "PaymentsOfDividendsCommonStock"]
BORROW = ["ProceedsFromIssuanceOfLongTermDebt", "ProceedsFromIssuanceOfDebt", "ProceedsFromIssuanceOfSeniorLongTermDebt"]
REPAY = ["RepaymentsOfLongTermDebt", "RepaymentsOfDebt", "RepaymentsOfSeniorDebt"]
BUYBACK = ["PaymentsForRepurchaseOfCommonStock", "PaymentsForRepurchaseOfEquity"]
ISSUE = ["ProceedsFromIssuanceOfCommonStock", "ProceedsFromStockOptionsExercised"]
SHORTNET = ["ProceedsFromRepaymentsOfShortTermDebt", "ProceedsFromRepaymentsOfCommercialPaper"]
CHG = ["CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseExcludingExchangeRateEffect",
       "CashAndCashEquivalentsPeriodIncreaseDecreaseExcludingExchangeRateEffect",
       "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect", "CashAndCashEquivalentsPeriodIncreaseDecrease"]
FX = ["EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "EffectOfExchangeRateOnCashAndCashEquivalents",
      "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsIncludingDisposalGroupAndDiscontinuedOperations"]

ASSETS = ["Assets"]
TOTAL = ["LiabilitiesAndStockholdersEquity"]
LIAB = ["Liabilities"]
OWN = ["StockholdersEquity"]
EQ = ["StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"]
MIN = ["MinorityInterest"]
CASH = ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "CashCashEquivalentsAndShortTermInvestments", "Cash"]
STI = ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "OtherShortTermInvestments"]
LTI = ["MarketableSecuritiesNoncurrent", "LongTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent", "OtherLongTermInvestments"]
REC = ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent", "AccountsNotesAndLoansReceivableNetCurrent"]
INV = ["InventoryNet", "InventoryFinishedGoodsNetOfReserves"]
PPE = ["PropertyPlantAndEquipmentNet", "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization"]
PPE_ALSO = ["PublicUtilitiesPropertyPlantAndEquipmentNet",                              # a utility's network, often beside a small "other" plant line
            "PropertyPlantAndEquipmentExcludingLessorAssetUnderOperatingLeaseAfterAccumulatedDepreciation"]    # General Motors: plant apart from cars it leases out
INTANG = ["IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"]
GOOD = ["Goodwill"]
EQM = ["EquityMethodInvestments", "LongTermInvestmentsAndReceivablesNet"]
CA, CL = ["AssetsCurrent"], ["LiabilitiesCurrent"]
PAY = ["AccountsPayableCurrent", "AccountsPayableAndAccruedLiabilitiesCurrent", "AccountsPayableTradeCurrent"]
LTD = ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations", "LongTermDebtNoncurrentAndFinanceLeaseLiabilityNoncurrent", "SeniorLongTermNotes"]
LTD_ALL = ["LongTermDebt", "DebtAndCapitalLeaseObligations"]
LTD_CUR = ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent", "DebtCurrent"]
STD = ["CommercialPaper", "ShortTermBorrowings", "OtherShortTermBorrowings"]
LEASE = ["OperatingLeaseLiabilityNoncurrent"]
LEASE_FIN = ["FinanceLeaseLiabilityNoncurrent"]
CAPSTOCK = ["CommonStockValue"]
TEMP = ["TemporaryEquityCarryingAmountAttributableToParent", "RedeemableNoncontrollingInterestEquityCarryingAmount", "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests"]

# SIC codes whose accounts need their own model
FINANCE = {**{c: "bank" for c in range(6000, 6200)}, **{c: "insurer" for c in range(6300, 6412)}, 6726: "fund", 6798: "REIT", 6792: "fund", 6799: "fund",
           6211: "broker", 6282: "asset manager", 6221: "broker", 6770: "blank cheque company"}


def facts_of(doc):
    g = doc.get("facts", {}).get("us-gaap", {})
    return g, doc.get("facts", {}).get("dei", {})


def annual(g, tag, unit="USD"):
    """{fiscal year end: (value, accession, filed)} from 10-K reports, durations of about a year, the latest filing winning."""
    out = {}
    for f in g.get(tag, {}).get("units", {}).get(unit, []):
        if not f.get("form", "").startswith("10-K") or "start" not in f:
            continue
        d = (dt.date.fromisoformat(f["end"]) - dt.date.fromisoformat(f["start"])).days
        if not 350 <= d <= 380:
            continue
        k = f["end"]
        if k not in out or f["filed"] > out[k][2]:
            out[k] = (f["val"], f["accn"], f["filed"])
    return out


def instant(g, tag, unit="USD"):
    out = {}
    for f in g.get(tag, {}).get("units", {}).get(unit, []):
        if not f.get("form", "").startswith("10-K") or "start" in f:
            continue
        k = f["end"]
        if k not in out or f["filed"] > out[k][2]:
            out[k] = (f["val"], f["accn"], f["filed"])
    return out


def same_year(a: str, b: str) -> bool:
    """Two year ends a few days apart are one year, dated once by the calendar and once by its 52- or 53-week end (31 December 2022 and 1 January 2023)."""
    return 0 < (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days <= 14


class Book:
    def __init__(self, g):
        self.g, self.cache = g, {}

    def _s(self, tag, dur):
        if (tag, dur) not in self.cache:
            self.cache[(tag, dur)] = (annual if dur else instant)(self.g, tag)
        return self.cache[(tag, dur)]

    def one(self, tags, end, dur=True):
        """(value in US$ million, tag) or (None, None)."""
        for t in tags:
            v = self._s(t, dur).get(end)
            if v is not None:
                return v[0] / M, t
        return None, None

    def v(self, tags, end, dur=True, default=0.0):
        x, _ = self.one(tags, end, dur)
        return default if x is None else x


def year(b: Book, end: str):
    v = lambda tags, d=True: b.v(tags, end, d)
    rev, _ = b.one(REV, end)
    if rev is None:
        return None
    op, _ = b.one(OPINC, end)
    floor = max(b.v(COGS, end), op or 0.0)
    if rev < floor:                                      # a total smaller than its own cost of sales or operating profit is some part (General Mills: a joint venture's sales)
        rev = next((x for x in (b.v([t], end, default=None) for t in REV) if x is not None and x >= floor), rev)
    costs, _ = b.one(COSTS, end)
    if costs is not None and costs < b.v(COGS, end):     # some type only one block of costs on this line; a total cannot be smaller than cost of sales
        costs = None
    whole, _ = b.one(WHOLE, end)
    net, _ = b.one(NET, end)
    nci = v(NCI)
    if whole is None and net is None:
        return None
    pat = whole if whole is not None else net + nci
    tax, assoc, disc, fin = v(TAX), v(ASSOC), v(DISC), v(INT)
    dep, _t = b.one(DEP, end)
    if dep is None:                                      # some file the two halves apart
        dep = v(DEP_PARTS[0]) + v(DEP_PARTS[1])
    if not dep:
        dep = v(DEP_LAST)
    if op is None:
        op = rev - costs if costs is not None else pat + tax - assoc - disc + fin
    # Intangibles bought with other companies wear off in the accounts but are never bought again. Their amortisation is
    # set apart as a one-off, and the intangibles sit with goodwill, so the rules do not plan to replace them.
    amort, _a = b.one(AMORT, end)
    amort = amort if amort is not None and 0 < amort < dep else 0.0
    pbt = pat + tax - assoc - disc                       # before tax and before the share of associates, from the profit itself
    oth = pbt - op + fin                                 # everything between operating profit and profit before tax, interest put back
    dep -= amort
    total_cost = rev - op - amort                        # every operating cost, depreciation included, amortisation of what was bought not
    goods = min(v(COGS), total_cost)
    staff = 0.0
    other = total_cost - goods - dep
    if other < 0:                                        # depreciation sits inside cost of sales
        goods, other = max(0.0, goods + other), 0.0
    P = {"RevenueFromOperations": rev, "CostOfMaterialsConsumed": goods, "EmployeeBenefitExpense": staff, "OtherExpenses": other,
         "DepreciationDepletionAndAmortisationExpense": dep, "OtherIncome": oth, "FinanceCosts": fin, "ProfitBeforeTax": pbt + assoc + disc,
         "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod": assoc, "ProfitLossFromDiscontinuedOperationsAfterTax": disc,
         "ExceptionalItemsBeforeTax": -amort, "TaxExpense": tax, "ProfitLossForPeriod": pat, "ProfitOrLossAttributableToOwnersOfParent": pat - nci,
         "ProfitOrLossAttributableToNonControllingInterests": nci,
         "CashFlowsFromUsedInOperatingActivities": v(CFO), "CashFlowsFromUsedInInvestingActivities": v(CFI), "CashFlowsFromUsedInFinancingActivities": v(CFF),
         "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities": -v(CAPEX), "PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities": -v(SOFT),
         "ProceedsFromBorrowingsClassifiedAsFinancingActivities": v(BORROW) + max(0.0, v(SHORTNET)),
         "RepaymentsOfBorrowingsClassifiedAsFinancingActivities": v(REPAY) + max(0.0, -v(SHORTNET)),
         "DividendsPaidClassifiedAsFinancingActivities": -v(DIV), "PaymentsToAcquireOrRedeemEntitysShares": -v(BUYBACK), "ProceedsFromIssuingShares": v(ISSUE)}
    chg, _ = b.one(CHG, end)
    if chg is not None:
        P["IncreaseDecreaseInCashAndCashEquivalentsBeforeEffectOfExchangeRateChanges"] = chg if "Excluding" in _ else chg - v(FX)
    w = lambda tags: b.v(tags, end, False)
    assets, _ = b.one(ASSETS, end, False)
    if not assets:
        return None
    own, _ = b.one(OWN, end, False)
    eq, _ = b.one(EQ, end, False)
    mi = w(MIN)
    own = own if own is not None else (eq - mi if eq is not None else 0.0)   # some file only the total with outside shareholders
    eq = eq if eq is not None else own + mi
    temp = w(TEMP)                                       # redeemable shares between debt and equity: counted with liabilities
    total = b.v(TOTAL, end, False, assets)
    liab, _ = b.one(LIAB, end, False)
    lt, _ = b.one(LTD, end, False)
    cur = w(LTD_CUR) + w(STD)
    if lt is None:
        lt = max(0.0, w(LTD_ALL) - w(LTD_CUR))
    B = {"Assets": assets, "EquityAndLiabilities": total, "Equity": eq, "EquityAttributableToOwnersOfParent": own, "NonControllingInterest": mi,
         "Liabilities": liab if liab is not None else total - eq, "CashAndCashEquivalents": w(CASH), "CurrentInvestments": w(STI),
         "NoncurrentInvestments": w(LTI), "TradeReceivablesCurrent": w(REC), "Inventories": w(INV), "PropertyPlantAndEquipment": max([w(PPE)] + [w([t]) for t in PPE_ALSO]),
         "OtherIntangibleAssets": 0.0 if amort else w(INTANG), "Goodwill": w(GOOD) + (w(INTANG) if amort else 0.0), "InvestmentsAccountedForUsingEquityMethod": w(EQM), "CurrentAssets": w(CA),
         "CurrentLiabilities": w(CL), "TradePayablesCurrent": w(PAY), "BorrowingsCurrent": cur, "BorrowingsNoncurrent": lt + w(LEASE_FIN),
         "OtherNoncurrentFinancialLiabilities": w(LEASE), "EquityShareCapital": w(CAPSTOCK), "OtherEquity": own - w(CAPSTOCK)}
    if liab is not None and temp and abs(liab + eq + temp - total) < abs(liab + eq - total):
        B["Liabilities"] = liab + temp
    B = {k: round(x, 3) for k, x in B.items()}
    P = {k: round(x, 3) for k, x in P.items()}
    return P, B


# Banks, insurers, REITs and other financial companies: on the lender form, valued on net worth and the return on it.
# Preferred shares are taken out of both, so the value is for common shareholders.
FIN_REV = ["Revenues", "RevenuesNetOfInterestExpense", "RevenueFromContractWithCustomerExcludingAssessedTax"]
FIN_INT = ["InterestAndDividendIncomeOperating", "InterestIncomeOperating", "InterestAndFeeIncomeLoansAndLeases"]
FIN_INTX = ["InterestExpense", "InterestExpenseOperating", "InterestExpenseDeposits"]
FIN_NONINT = ["NoninterestIncome"]
FIN_OPEX = ["NoninterestExpense", "OperatingExpenses", "BenefitsLossesAndExpenses", "CostsAndExpenses"]
FIN_PROV = ["ProvisionForLoanLeaseAndOtherLosses", "ProvisionForLoanAndLeaseLosses", "ProvisionForCreditLosses"]
PBT = ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
       "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"]
COMMON_PAT = ["NetIncomeLossAvailableToCommonStockholdersBasic"]
PREF_DIV = ["PreferredStockDividendsIncomeStatementImpact", "DividendsPreferredStock"]
PREF = ["PreferredStockValue", "PreferredStockValueOutstanding", "PreferredStockIncludingAdditionalPaidInCapital", "PreferredStockIncludingAdditionalPaidInCapitalNetOfDiscount",
        "PreferredStockLiquidationPreferenceValue"]
LOANS = ["LoansAndLeasesReceivableNetReportedAmount", "FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLoss", "LoansAndLeasesReceivableNetOfDeferredIncome"]
DEPOS = ["Deposits"]
FIN_INV = ["AvailableForSaleSecuritiesDebtSecurities", "DebtSecuritiesAvailableForSaleExcludingAccruedInterest", "Investments", "MarketableSecurities"]
HTM = ["HeldToMaturitySecurities", "DebtSecuritiesHeldToMaturityExcludingAccruedInterestAfterAllowanceForCreditLoss"]
DEBT = ["LongTermDebt", "LongTermDebtNoncurrent", "DebtInstrumentCarryingAmount", "SecuredDebt"]
BARGAIN = ["BusinessCombinationBargainPurchaseGainRecognizedAmount"]     # a failed bank bought for less than its net assets: in profit once, never again


def fin_year(b: Book, end: str):
    v = lambda tags, d=True: b.v(tags, end, d)
    whole, _ = b.one(WHOLE, end)
    net, _ = b.one(NET, end)
    if whole is None and net is None:
        return None
    nci = v(NCI)
    net = net if net is not None else whole - nci
    common, _ = b.one(COMMON_PAT, end)
    common = common if common is not None else net - v(PREF_DIV)
    assets, _ = b.one(ASSETS, end, False)
    own, _ = b.one(OWN, end, False)
    eq, _ = b.one(EQ, end, False)
    mi = b.v(MIN, end, False)
    if own is None and eq is not None:
        own = eq - mi
    if not assets or own is None:
        return None
    own_common = own - b.v(PREF, end, False)
    rev, _ = b.one(FIN_REV, end)
    intr, intx, nonint = v(FIN_INT), v(FIN_INTX), v(FIN_NONINT)
    if rev is None:
        rev = intr + nonint
    pbt, _ = b.one(PBT, end)
    P = {"RevenueFromOperations": rev, "InterestEarned": intr, "FinanceCosts": intx, "OtherIncome": nonint, "OtherExpenses": v(FIN_OPEX),
         "ImpairmentOnFinancialInstruments": v(FIN_PROV), "ProfitBeforeTax": pbt if pbt is not None else net + nci + v(TAX), "TaxExpense": v(TAX),
         "ProfitLossForPeriod": whole if whole is not None else net + nci, "ProfitOrLossAttributableToOwnersOfParent": common,
         "ProfitOrLossAttributableToNonControllingInterests": nci, "CashFlowsFromUsedInOperatingActivities": v(CFO),
         "CashFlowsFromUsedInInvestingActivities": v(CFI), "CashFlowsFromUsedInFinancingActivities": v(CFF), "DividendsPaidClassifiedAsFinancingActivities": -v(DIV)}
    if v(BARGAIN):
        P["BargainPurchaseGain"] = v(BARGAIN)
    B = {"Assets": assets, "EquityAndLiabilities": b.v(TOTAL, end, False, assets), "EquityAttributableToOwnersOfParent": own_common,
         "Equity": eq if eq is not None else own + mi, "NonControllingInterest": mi, "PreferredShares": own - own_common,
         "Loans": b.v(LOANS, end, False), "Investments": b.v(FIN_INV, end, False) + b.v(HTM, end, False), "Deposits": b.v(DEPOS, end, False),
         "Borrowings": b.v(DEBT, end, False) + b.v(STD, end, False), "CashAndCashEquivalents": b.v(CASH, end, False)}
    return {k: round(x, 3) for k, x in P.items()}, {k: round(x, 3) for k, x in B.items()}


def files_10k_any(g) -> bool:
    return bool(profit(g))


def profit(g):
    """{year end: (profit, accession, filed)} from 10-Ks: the whole profit, else the owners' net income, else the common
    shareholders' (some stopped typing the line above it)."""
    out = {}
    for t in ("ProfitLoss", "NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"):
        for k, v in annual(g, t).items():
            out.setdefault(k, v)
    return out


def shares(dei, g):
    """Shares in issue, in millions, with the date and where it came from.

    The cover of the latest report first, every class added up. Companies with several classes often put each class on
    the cover separately, which these files leave out, so their cover count can be years old: a count older than a year
    is not used. Then the balance sheet count, then the average count after options in the latest quarter.
    """
    def latest(rows):
        if not rows:
            return None
        last = max(rows, key=lambda f: (f["end"], f["filed"]))
        return sum(f["val"] for f in rows if f["accn"] == last["accn"] and f["end"] == last["end"]), last["end"]

    newest = max((f["end"] for t in ("Assets", "NetIncomeLoss") for f in g.get(t, {}).get("units", {}).get("USD", [])), default="0")
    cutoff = (dt.date.fromisoformat(newest) - dt.timedelta(400)).isoformat() if newest != "0" else "0"
    quarter = [f for f in g.get("WeightedAverageNumberOfDilutedSharesOutstanding", {}).get("units", {}).get("shares", [])
               if "start" in f and 80 <= (dt.date.fromisoformat(f["end"]) - dt.date.fromisoformat(f["start"])).days <= 100]
    for rows, where in ((dei.get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", []), "the cover of its latest SEC report"),
                        (g.get("CommonStockSharesOutstanding", {}).get("units", {}).get("shares", []), "the balance sheet of its latest SEC report"),
                        (quarter, "the average count, after options, in the latest quarter it reported")):
        got = latest(rows)
        if got and got[1] >= cutoff and got[0] > 0:
            return got[0] / M, got[1], where
    ni, eps = annual(g, "NetIncomeLoss"), annual(g, "EarningsPerShareDiluted", "USD/shares")
    both = sorted(set(ni) & set(eps))
    if both and both[-1] >= cutoff and eps[both[-1]][0] > 0 and ni[both[-1]][0] > 0:    # profit over profit a share, in the latest year
        return ni[both[-1]][0] / eps[both[-1]][0] / M, both[-1], "its profit over its profit a share after options, in the latest year"
    return None, None, None


def market(px, gspc_weeks, today):
    """Yahoo weekly chart -> the market record the model reads."""
    r = px["chart"]["result"][0]
    meta, ts, q = r["meta"], r.get("timestamp") or [], r["indicators"]["quote"][0]
    adj = (r["indicators"].get("adjclose") or [{}])[0].get("adjclose")
    closes = q["close"]
    wk = {dt.datetime.utcfromtimestamp(t).date().isoformat(): c for t, c in zip(ts, closes) if c is not None}
    divs = sorted((dt.datetime.utcfromtimestamp(d["date"]).date().isoformat(), round(d["amount"], 4)) for d in (r.get("events", {}).get("dividends") or {}).values())
    splits = sorted((dt.datetime.utcfromtimestamp(s["date"]).date().isoformat(), s["numerator"] / s["denominator"], f"{s['numerator']:g}-for-{s['denominator']:g} split")
                    for s in (r.get("events", {}).get("splits") or {}).values())
    date = dt.datetime.utcfromtimestamp(meta["regularMarketTime"]).date().isoformat()
    return {"date": date, "price": round(meta["regularMarketPrice"], 2), "hi": meta.get("fiftyTwoWeekHigh"), "lo": meta.get("fiftyTwoWeekLow"),
            "divs": [list(d) for d in divs], "splits": [list(s) for s in splits], "wk_map": wk}


def beta(wk, idx):
    days = sorted(set(wk) & set(idx))
    pairs = []
    for a, b in zip(days, days[1:]):
        if (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days <= 11:
            pairs.append((wk[b] / wk[a] - 1, idx[b] / idx[a] - 1))
    if len(pairs) < 52:
        return None, len(pairs)
    mx, my = sum(p[1] for p in pairs) / len(pairs), sum(p[0] for p in pairs) / len(pairs)
    cov = sum((p[0] - my) * (p[1] - mx) for p in pairs)
    var = sum((p[1] - mx) ** 2 for p in pairs)
    return round(cov / var, 3), len(pairs)


SMALL = {"Inc", "Corp", "Co", "Ltd", "Plc", "Llc", "Lp", "Nv", "Sa", "Ag", "Se", "Of", "And", "The", "De"}
TITLE = {"CO", "INC", "COM", "THE", "AND", "OF", "DE", "LTD", "NEW", "LLC", "ONE", "OIL", "GAS", "ELI", "BIO", "AIR", "CAT", "CAP", "FOX", "BOX", "ICE", "SUN", "RED", "WEB"}
FIXED = {"JPMORGAN": "JPMorgan", "MCDONALDS": "McDonald's", "MCKESSON": "McKesson", "PAYPAL": "PayPal", "ADP": "ADP", "PEPSICO": "PepsiCo", "EBAY": "eBay"}
KEEP = {"AT&T", "IBM", "3M", "CVS", "UPS", "HCA", "AMD", "NVIDIA", "PG&E", "II", "III", "USA", "US", "NV", "SA", "AG", "SE", "PLC", "LP", "L.P.", "PJSC"}


def tidy(name: str) -> str:
    """SEC names often come in capitals: MICROSOFT CORP becomes Microsoft Corp. Short known forms stay as they are."""
    import re
    name = re.sub(r"\s*/[A-Za-z]{2,3}/?$", "", name.strip()).strip(" /")
    out = []
    for w in name.split():
        if w in FIXED:
            out.append(FIXED[w])
        elif w in KEEP or not w.isupper() or (len(w) <= 3 and w.isalpha() and w not in TITLE):
            out.append(w)
        else:
            out.append(w.title().replace("'S", "'s").replace("’S", "’s"))
        if len(out) > 1 and out[-1].lower() in ("of", "and", "the", "for"):
            out[-1] = out[-1].lower()
    return " ".join(out)


# New parent companies that took over an older registrant one for one, so the older filings are the same business's history.
PREDECESSOR = {2115436: (34088,)}                    # ExxonMobil Holdings Corp, from Exxon Mobil Corp (Texas move, 1 July 2026)
PREDECESSOR_UNTIL = {34088: "2026-07-01"}            # filings before this date were made by the older company
PREDECESSOR_SIC = {2115436: ("2911", "Petroleum Refining")}


def merged(old: dict, new: dict) -> dict:
    """Facts of the company that was replaced, with the new parent's own facts added after them."""
    out = {"cik": new.get("cik") or old.get("cik"), "entityName": new.get("entityName") or old.get("entityName"), "facts": {}}
    for doc in (old, new):
        for ns, tags in (doc.get("facts") or {}).items():
            for tag, body in tags.items():
                t = out["facts"].setdefault(ns, {}).setdefault(tag, {k: v for k, v in body.items() if k != "units"} | {"units": {}})
                for unit, rows in body.get("units", {}).items():
                    t["units"].setdefault(unit, []).extend(rows)
    return out


def industry(sic: str) -> str:
    """A plain sector name for the SEC's industry label (see sectors.py)."""
    from .sectors import plain
    s = (sic or "").title().replace(", Nec", "").replace(" Nec", "").replace(", Etc.", "").replace("Etc.", "").strip(" ,")
    s = s.replace("Services-", "").replace("Retail-", "Retail, ").replace("Wholesale-", "Wholesale, ")
    return plain(s)


US_STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA PR RI SC SD TN TX UT VT VA WA WV WI WY".split())
NO_10K = ("It has not filed a full-year report (10-K) with the SEC yet: it listed, or took its present form, too recently. "
          "Its model builds itself from its first 10-K.")


def domestic(sub: dict, doc: dict) -> bool:
    """A company formed in a US state that has never filed a foreign company's annual report (20-F, 40-F) or its interim one (6-K):
    with no 10-K figures yet, it is new (a recent listing or spin-off, or a new parent company), not foreign."""
    if (sub.get("stateOfIncorporation") or "").upper() not in US_STATES:
        return False
    return not any(f.get("form", "").split("/")[0] in ("20-F", "40-F", "6-K")
                   for tags in (doc.get("facts") or {}).values() for body in tags.values() for rows in body.get("units", {}).values() for f in rows)


def main() -> None:
    from . import foreign
    work = sys.argv[1]
    pick = json.load(open(os.path.join(work, "pick.json")))
    z = zipfile.ZipFile(os.path.join(work, "companyfacts.zip"))
    names = set(z.namelist())
    g0 = json.load(open(os.path.join(work, "px", "_GSPC.json")))["chart"]["result"][0]
    idx = {dt.datetime.utcfromtimestamp(t).date().isoformat(): c for t, c in zip(g0["timestamp"], g0["indicators"]["quote"][0]["close"]) if c is not None}
    weeks = sorted(idx)
    shards, stats, fx_cache = collections.defaultdict(dict), collections.Counter(), {}
    for c in pick:
        sub = json.load(open(os.path.join(work, "sub", f"{c['cik']}.json")))
        fn = f"CIK{c['cik']:010d}.json"
        rec = {"id": "us-" + c["ticker"].lower().replace(".", "-"), "sym": c["ticker"], "name": tidy(sub.get("name") or c["name"]), "industry": industry(sub.get("sicDescription")),
               "listed": None, "basis": "C", "kind": None, "years": [], "cc": "US", "cik": c["cik"], "exchange": c["exchange"]}
        if not sub.get("sic") and c["cik"] in PREDECESSOR_SIC:
            sub["sic"], sub["sicDescription"] = PREDECESSOR_SIC[c["cik"]]
            rec["industry"] = industry(sub["sicDescription"])
        sic = int(sub.get("sic") or 0)
        rec["finance"] = FINANCE.get(sic)
        doc = json.loads(z.read(fn)) if fn in names else {}
        for old in PREDECESSOR.get(c["cik"], ()):        # a new parent company files little yet; its history is under the company it replaced
            pf = f"CIK{old:010d}.json"
            if pf in names:
                doc = merged(json.loads(z.read(pf)), doc)
        g, dei = facts_of(doc)
        files_10k = bool(g) and files_10k_any(g)
        divisor = 1.0
        if files_10k:
            b = Book(g)
            ends = sorted(profit(g))
            ends = [e for e in ends if e >= "2020-06-30"]
            ends = [e for e, nxt in zip(ends, ends[1:] + ["9999-12-31"]) if not same_year(e, nxt)][-5:]
            for e in ends:
                got = (fin_year if rec["finance"] else year)(b, e)
                if got is None:
                    continue
                P, B = got
                _, accn, filed = annual(g, "NetIncomeLoss").get(e) or annual(g, "ProfitLoss").get(e) or profit(g)[e]
                who = next((old for old, since in PREDECESSOR_UNTIL.items() if old in PREDECESSOR.get(c["cik"], ()) and filed < since), c["cik"])
                rec["years"].append({"end": e, "P": P, "B": B, "days": 365, "aud": "A",
                                     "url": f"https://www.sec.gov/Archives/edgar/data/{who}/{accn.replace('-', '')}/"})
            if not rec["years"]:
                rec["why"] = "The SEC holds no full-year 10-K figures for it in the standard form."
        elif doc:
            divisor = foreign.build(rec, doc, work, fx_cache)
            if not rec["years"] and domestic(sub, doc):
                rec["why"] = NO_10K
        else:
            rec["why"] = "The SEC holds no yearly figures for it."
        rec["kind"] = None if not rec["years"] else "nbfc" if rec["finance"] else "ordinary"
        if rec["years"]:
            sh, sh_date, sh_src = shares(dei, g if files_10k else doc.get("facts", {}).get("ifrs-full") or g)
            if not sh and rec.get("foreign"):
                sh, sh_date, sh_src = foreign.shares_from_eps(rec, doc)
            if not sh:
                rec["why"] = "Its share count is not in the SEC's files in a form that can be read: it reports each class of shares apart."
            elif c["ticker"] == "BRK-B":                  # counted in class A shares; one class A is 1,500 class B
                sh, sh_src = sh * 1500, sh_src + ", in class A shares, times 1,500, the class B shares each converts into"
            elif divisor and divisor != 1:                # what trades is a receipt for `divisor` shares
                sh, sh_src = sh / divisor, sh_src + f", divided by {divisor:g}, the company shares behind each one traded in New York"
            pxp = os.path.join(work, "px", c["ticker"] + ".json")
            if sh and os.path.exists(pxp):
                try:
                    mk = market(json.load(open(pxp)), weeks, None)
                except (KeyError, TypeError, IndexError):
                    mk = None
                if mk:
                    wk = mk.pop("wk_map")
                    bt, nweeks = beta(wk, idx)
                    mk.update(beta=bt, weeks=nweeks, shares=round(sh, 4), shares_date=sh_date, shares_src=sh_src, face=None, wk=[wk.get(d) for d in weeks])
                    rec["m"] = mk
                    if rec.get("foreign"):                 # a check that the share count and the price are for the same thing
                        last = rec["years"][-1]
                        pat = last["P"].get("ProfitOrLossAttributableToOwnersOfParent") or 0
                        own = last["B"].get("EquityAttributableToOwnersOfParent") or 0
                        cap = mk["price"] * mk["shares"]
                        if (pat > 0 and not 2 < cap / pat < 250) or (own > 0 and not 0.05 < cap / own < 150):
                            rec.pop("m")
                            rec["why"] = ("Its share count and the price of what trades in New York do not line up, so the number of shares behind each "
                                          "receipt cannot be read with confidence. It is left without a value rather than shown with a wrong one.")
        stats[rec["kind"] or rec["finance"] or "none"] += 1
        shards[sum(map(ord, rec["id"])) % SHARDS][rec["id"]] = rec
    os.makedirs(OUT, exist_ok=True)
    for i in range(SHARDS):
        with open(os.path.join(OUT, f"{i:02d}.json.gz"), "wb") as f:
            f.write(gzip.compress(json.dumps(shards[i], separators=(",", ":")).encode(), 9, mtime=0))
    json.dump({"weeks": weeks, "index": [idx[d] for d in weeks], "index_name": "S&P 500"}, open(os.path.join(OUT, "market.json"), "w"))
    print(dict(stats))


if __name__ == "__main__":
    main()
