"""Results filed with the exchange (XBRL, rupees) -> the engine's line items (₹ crore).

Every listed company files its audited results in one standard format, so one mapping serves them all. Nothing is
estimated. Where the filing gives a total and most of its parts, the line that is left over is the total less the
parts, and the totals the company printed are then checked against each other: assets against equity and liabilities,
profit rebuilt line by line against reported profit, and the three cash flows against the change in cash.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

CR = 1e7
CASH = [
    ("CashFlowsFromUsedInOperatingActivities", "Cash flow from operations", 1), ("PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", "Purchase of property, plant and equipment", 0),
    ("PurchaseOfTangibleAssetsClassifiedAsInvestingActivities", "Purchase of tangible assets", 0),
    ("PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities", "Purchase of intangible assets", 0), ("PurchaseOfIntangibleAssetsUnderDevelopment", "Purchase of intangibles under development", 0),
    ("PurchaseOfInvestmentPropertyClassifiedAsInvestingActivities", "Purchase of investment property", 0), ("CashFlowsFromUsedInInvestingActivities", "Cash flow from investing", 1),
    ("ProceedsFromIssuingSharesClassifiedAsFinancingActivities", "Raised by issuing shares", 0), ("ProceedsFromIssuingShares", "Raised by issuing shares", 0),
    ("PaymentsToAcquireOrRedeemEntitysShares", "Spent on buying back shares", 0), ("ProceedsFromIssuingDebenturesNotesBondsEtc", "Raised by issuing bonds and debentures", 0),
    ("ProceedsFromBorrowingsClassifiedAsFinancingActivities", "Borrowed", 0), ("RepaymentsOfBorrowingsClassifiedAsFinancingActivities", "Borrowings repaid", 0),
    ("PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities", "Lease payments", 0), ("InterestPaidClassifiedAsFinancingActivities", "Interest paid", 0),
    ("DividendsPaidClassifiedAsFinancingActivities", "Dividends paid", 0), ("CashFlowsFromUsedInFinancingActivities", "Cash flow from financing", 1),
    ("IncreaseDecreaseInCashAndCashEquivalentsBeforeEffectOfExchangeRateChanges", "Change in cash before exchange effects", 0),
    ("EffectOfExchangeRateChangesOnCashAndCashEquivalents", "Exchange effects on cash", 0), ("IncreaseDecreaseInCashAndCashEquivalents", "Change in cash", 1)]
_TAX = [("ProfitBeforeExceptionalItemsAndTax", "Profit before exceptional items and tax", 0), ("ExceptionalItemsBeforeTax", "Exceptional items", 0), ("ProfitBeforeTax", "Profit before tax", 1), ("TaxExpense", "Tax", 0),
        ("NetMovementInRegulatoryDeferralAccountBalancesRelatedToProfitOrLossAndTheRelatedDeferredTaxMovement", "Movement in regulatory deferral accounts", 0),
        ("ProfitLossFromDiscontinuedOperationsAfterTax", "Profit from discontinued businesses, after tax", 0),
        ("ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod", "Share of profit of associates and joint ventures", 0), ("ProfitLossForPeriod", "Profit for the year", 1),
        ("ProfitOrLossAttributableToOwnersOfParent", "of which to the owners", 0), ("ProfitOrLossAttributableToNonControllingInterests", "of which to minority shareholders", 0)]
_EQ = [("EquityShareCapital", "Share capital", 0), ("OtherEquity", "Reserves and other equity", 0), ("EquityAttributableToOwnersOfParent", "Equity of the owners", 0), ("NonControllingInterest", "Minority interest", 0), ("Equity", "Total equity", 1)]
# What each kind of filer prints, in the order of the exchange's own form: (tag, plain name, is it a total)
FORMS: Dict[str, Dict[str, List[Tuple[str, str, int]]]] = {
    "ordinary": {
        "Profit and loss": [("RevenueFromOperations", "Revenue from operations", 1), ("OtherIncome", "Other income", 0), ("Income", "Total income", 1), ("CostOfMaterialsConsumed", "Cost of materials", 0),
            ("PurchasesOfStockInTrade", "Goods bought for resale", 0), ("ChangesInInventoriesOfFinishedGoodsWorkInProgressAndStockInTrade", "Change in stock", 0), ("EmployeeBenefitExpense", "Staff cost", 0),
            ("FinanceCosts", "Finance cost", 0), ("DepreciationDepletionAndAmortisationExpense", "Depreciation and amortisation", 0), ("OtherExpenses", "Other expenses", 0), ("Expenses", "Total expenses", 1)] + _TAX,
        "Balance sheet": [("PropertyPlantAndEquipment", "Property, plant and equipment", 0), ("CapitalWorkInProgress", "Capital work in progress", 0), ("InvestmentProperty", "Investment property", 0), ("Goodwill", "Goodwill", 0),
            ("OtherIntangibleAssets", "Other intangible assets", 0), ("IntangibleAssetsUnderDevelopment", "Intangibles under development", 0), ("BiologicalAssetsOtherThanBearerPlants", "Biological assets", 0),
            ("InvestmentsAccountedForUsingEquityMethod", "Associates and joint ventures", 0), ("NoncurrentInvestments", "Investments, long-term", 0), ("TradeReceivablesNoncurrent", "Trade receivables, long-term", 0),
            ("LoansNoncurrent", "Loans, long-term", 0), ("OtherNoncurrentFinancialAssets", "Other financial assets, long-term", 0), ("DeferredTaxAssetsNet", "Deferred tax assets", 0), ("OtherNoncurrentAssets", "Other long-term assets", 0),
            ("NoncurrentAssets", "Long-term assets", 1), ("Inventories", "Inventories", 0), ("CurrentInvestments", "Investments, current", 0), ("TradeReceivablesCurrent", "Trade receivables", 0),
            ("CashAndCashEquivalents", "Cash and cash equivalents", 0), ("BankBalanceOtherThanCashAndCashEquivalents", "Other bank balances", 0), ("LoansCurrent", "Loans, current", 0),
            ("OtherCurrentFinancialAssets", "Other financial assets, current", 0), ("CurrentTaxAssets", "Current tax assets", 0), ("OtherCurrentAssets", "Other current assets", 0), ("CurrentAssets", "Current assets", 1),
            ("NoncurrentAssetsClassifiedAsHeldForSale", "Assets held for sale", 0), ("RegulatoryDeferralAccountDebitBalancesAndRelatedDeferredTaxAssets", "Regulatory deferral balances", 0), ("Assets", "Total assets", 1)] + _EQ + [
            ("BorrowingsNoncurrent", "Borrowings, long-term", 0), ("TradePayablesNoncurrent", "Trade payables, long-term", 0), ("OtherNoncurrentFinancialLiabilities", "Leases and other financial liabilities, long-term", 0),
            ("ProvisionsNoncurrent", "Provisions, long-term", 0), ("DeferredTaxLiabilitiesNet", "Deferred tax liabilities", 0), ("OtherNoncurrentLiabilities", "Other long-term liabilities", 0), ("NoncurrentLiabilities", "Long-term liabilities", 1),
            ("BorrowingsCurrent", "Borrowings, current", 0), ("TradePayablesCurrent", "Trade payables", 0), ("OtherCurrentFinancialLiabilities", "Other financial liabilities, current", 0),
            ("OtherCurrentLiabilities", "Other current liabilities", 0), ("ProvisionsCurrent", "Provisions, current", 0), ("CurrentTaxLiabilities", "Current tax liabilities", 0), ("CurrentLiabilities", "Current liabilities", 1),
            ("Liabilities", "Total liabilities", 1), ("EquityAndLiabilities", "Equity and liabilities", 1)],
        "Cash flow": CASH},
    "nbfc": {
        "Profit and loss": [("InterestEarned", "Interest income", 0), ("DividendIncome", "Dividend income", 0), ("FeesAndCommissionIncome", "Fees and commission", 0), ("NetGainOnFairValueChanges", "Gains on fair value", 0),
            ("NetGainOnDerecognitionOfFinancialInstrumentsUnderAmortisedCostCategory", "Gains on selling loans", 0), ("RevenueFromSaleOfServices", "Services", 0), ("OtherRevenueFromOperations", "Other operating revenue", 0),
            ("RevenueFromOperations", "Revenue from operations", 1), ("OtherIncome", "Other income", 0), ("Income", "Total income", 1), ("FinanceCosts", "Finance cost", 0), ("FeesAndCommissionExpense", "Fees and commission paid", 0),
            ("NetLossOnFairValueChanges", "Losses on fair value", 0), ("ImpairmentOnFinancialInstruments", "Provision for bad loans", 0), ("EmployeeBenefitExpense", "Staff cost", 0),
            ("DepreciationDepletionAndAmortisationExpense", "Depreciation and amortisation", 0), ("OtherExpenses", "Other expenses", 0), ("Expenses", "Total expenses", 1)] + _TAX,
        "Balance sheet": [("CashAndCashEquivalents", "Cash and cash equivalents", 0), ("BankBalanceOtherThanCashAndCashEquivalents", "Other bank balances", 0), ("TradeReceivables", "Trade receivables", 0), ("Loans", "Loans", 0),
            ("Investments", "Investments", 0), ("OtherFinancialAssets", "Other financial assets", 0), ("NonFinancialAssets", "Non-financial assets", 0), ("Assets", "Total assets", 1)] + _EQ + [("DebtSecurities", "Debt securities", 0),
            ("Borrowings", "Borrowings", 0), ("Deposits", "Deposits", 0), ("SubordinatedLiabilities", "Subordinated debt", 0), ("OtherFinancialLiabilities", "Other financial liabilities", 0), ("NonFinancialLiabilities", "Non-financial liabilities", 0),
            ("Liabilities", "Total liabilities", 1), ("EquityAndLiabilities", "Equity and liabilities", 1)],
        "Cash flow": CASH},
    "bank": {
        "Profit and loss": [("InterestEarned", "Interest earned", 0), ("OtherIncome", "Other income", 0), ("Income", "Total income", 1), ("InterestExpended", "Interest paid", 0), ("EmployeesCost", "Staff cost", 0), ("OtherOperatingExpenses", "Other operating expenses", 0),
            ("OperatingExpenses", "Operating expenses", 1), ("OperatingProfitBeforeProvisionAndContingencies", "Operating profit before provisions", 1), ("ProvisionsOtherThanTaxAndContingencies", "Provisions, other than tax", 0),
            ("ExceptionalItems", "Exceptional items", 0), ("ProfitLossFromOrdinaryActivitiesBeforeTax", "Profit before tax", 1), ("TaxExpense", "Tax", 0), ("ExtraordinaryItems", "Extraordinary items", 0), ("ProfitLossForThePeriod", "Profit for the year", 1),
            ("ShareOfProfitLossOfAssociates", "Share of profit of associates", 0), ("ProfitLossOfMinorityInterest", "Minority shareholders' share", 0),
            ("ProfitLossAfterTaxesMinorityInterestAndShareOfProfitLossOfAssociates", "Profit to the owners", 1), ("GrossNonPerformingAssets", "Bad loans, gross", 0), ("NonPerformingAssets", "Bad loans, net of provisions", 0)],
        "Balance sheet": [("CashAndBalancesWithReserveBankOfIndia", "Cash and balances with the RBI", 0), ("BalancesWithBanksAndMoneyAtCallAndShortNotice", "Balances with banks", 0), ("Investments", "Investments", 0), ("Advances", "Loans (advances)", 0),
            ("FixedAssets", "Fixed assets", 0), ("OtherAssets", "Other assets", 0), ("Assets", "Total assets", 1), ("Capital", "Share capital", 0), ("ReservesAndSurplus", "Reserves and surplus", 0), ("MinorityInterest", "Minority interest", 0),
            ("EmployeesStockOptionsOutstanding", "Employee stock options", 0), ("MoneyReceivedAgainstShareWarrants", "Money received against warrants", 0), ("ShareApplicationMoneyPendingAllotment", "Share application money", 0),
            ("Deposits", "Deposits", 0), ("Borrowings", "Borrowings", 0), ("OtherLiabilitiesAndProvisions", "Other liabilities and provisions", 0), ("CapitalAndLiabilities", "Capital and liabilities", 1)],
        "Cash flow": CASH},
    "general": {
        "Profit and loss": [("GrossPremiumsWritten", "Gross premium written", 0), ("NetPremiumWritten", "Net premium written", 0), ("PremiumEarned", "Premium earned", 1), ("IncomeFromInvestmentsNet", "Investment income, policyholders", 0), ("NetCommission", "Commission, net", 0),
            ("OperatingExpensesRelatedToInsuranceBusiness", "Running costs of the insurance business", 0), ("IncurredClaims", "Claims incurred", 0), ("UnderwritingProfitOrLoss", "Underwriting profit", 1), ("OperatingProfitOrLoss", "Operating profit", 1),
            ("ShareholdersAccountIncomeFromInvestments", "Investment income, shareholders", 0), ("ProfitOrLossBeforeTax", "Profit before tax", 1), ("ProvisionForTax", "Tax", 0), ("ProfitLossAfterTax", "Profit for the year", 1)],
        "Balance sheet": [("ShareCapital", "Share capital", 0), ("ReservesAndSurplus", "Reserves and surplus", 0), ("ShareholdersFunds", "Shareholders' funds", 1), ("PolicyholdersFunds", "Policyholders' funds", 0), ("Borrowings", "Borrowings", 0), ("SourcesOfFunds", "Sources of funds", 1),
            ("InvestmentsShareholders", "Investments, shareholders", 0), ("InvestmentsPolicyholders", "Investments, policyholders", 0), ("InvestmentsShareholderFund", "Investments, shareholders' fund", 0), ("InvestmentsPolicyholdersFund", "Investments, policyholders' fund", 0),
            ("Loans", "Loans", 0), ("FixedAssets", "Fixed assets", 0), ("DeferredTaxAsset", "Deferred tax asset", 0), ("CurrentAssets", "Current assets", 0), ("CurrentLiabilitiesAndProvisions", "Current liabilities and provisions", 0),
            ("DebitBalanceInProfitAndLossAccountShareholdersAccount", "Accumulated losses", 0), ("ApplicationOfFunds", "Application of funds", 1)],
        "Cash flow": CASH},
    "life": {
        "Profit and loss": [("IncomeFirstYearPremium", "First-year premium", 0), ("IncomeRenewalPremium", "Renewal premium", 0), ("IncomeSinglePremium", "Single premium", 0), ("GrossPremiumIncome", "Gross premium", 1), ("NetPremiumIncome", "Net premium", 0),
            ("IncomeFromInvestmentsNet", "Investment income", 0), ("NetCommission", "Commission, net", 0), ("OperatingExpensesRelatedToInsuranceBusiness", "Running costs of the insurance business", 0), ("ExpensesOfManagement", "Expenses of management", 0),
            ("BenefitsPaidNet", "Benefits paid", 0), ("ChangeInActuarialLiability", "Change in what is owed to policyholders", 0), ("SurplusDeficit", "Surplus", 1), ("ProfitLossBeforeTax", "Profit before tax", 1), ("ProvisionsForTaxes", "Tax", 0),
            ("ProfitLossAfterTaxBeforeExtraordinaryItems", "Profit after tax, before extraordinary items", 0), ("ProfitLossAfterTaxAndExtraordinaryItems", "Profit for the year", 1)],
        "Balance sheet": [("ShareCapital", "Share capital", 0), ("ReservesAndSurplus", "Reserves and surplus", 0), ("CreditDebitFairValueChangeAccount", "Fair value account", 0), ("ShareholdersFunds", "Shareholders' funds", 1), ("Borrowings", "Borrowings", 0),
            ("PolicyholdersFunds", "Policyholders' funds", 0), ("FundsForFutureAppropriations", "Funds for future appropriation", 0), ("SourcesOfFunds", "Sources of funds", 1), ("InvestmentsShareholders", "Investments, shareholders", 0),
            ("InvestmentsPolicyholders", "Investments, policyholders", 0), ("AssetsHeldToCoverLinkLiabilities", "Assets backing unit-linked policies", 0), ("Loans", "Loans", 0), ("FixedAssets", "Fixed assets", 0), ("NetCurrentAssets", "Net current assets", 0),
            ("ApplicationOfFunds", "Application of funds", 1)],
        "Cash flow": CASH},
}
# The older form for companies outside Ind AS says the same things under other names.
OLD_NAMES = {"DepreciationAndAmortisationExpense": "DepreciationDepletionAndAmortisationExpense", "ExceptionalItems": "ExceptionalItemsBeforeTax", "Revenue": "Income", "ShareOfProfitLossOfAssociates": "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod",
             "ProfitLossOfMinorityInterest": "ProfitOrLossAttributableToNonControllingInterests", "ProfitLossForThePeriod": "ProfitLossForPeriod", "LongTermBorrowings": "BorrowingsNoncurrent", "ShortTermBorrowings": "BorrowingsCurrent",
             "TradePayables": "TradePayablesCurrent", "TradeReceivables": "TradeReceivablesCurrent", "ShareCapital": "EquityShareCapital", "ReservesAndSurplus": "OtherEquity", "ShareholdersFunds": "EquityAttributableToOwnersOfParent",
             "MinorityInterest": "NonControllingInterest", "OtherLongTermLiabilities": "OtherNoncurrentLiabilities", "LongTermProvisions": "ProvisionsNoncurrent", "ShortTermProvisions": "ProvisionsCurrent",
             "PropertyPlantAndEquipmentCapitalWorkInProgress": "CapitalWorkInProgress", "IntangibleAssets": "OtherIntangibleAssets", "IntangibleAssetsUnderDevelopmentOrWorkInProgress": "IntangibleAssetsUnderDevelopment",
             "LongTermLoansAndAdvances": "LoansNoncurrent", "ShortTermLoansAndAdvances": "LoansCurrent", "GoodwillOnConsolidation": "Goodwill",
             "PurchaseOfTangibleAssetsClassifiedAsInvestingActivities": "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", "ProceedsFromIssuingShares": "ProceedsFromIssuingSharesClassifiedAsFinancingActivities"}


def facts(kind: str, P: Dict[str, str], B: Dict[str, str], old: bool = False) -> Tuple[Dict[str, float], Dict[str, float]]:
    """The lines of the form that this kind of company files, in ₹ crore. Lines left blank are left out, and zeros are kept
    only for totals, so the stored record says exactly what was filed and no more."""
    if old:
        ren = lambda d: {**{OLD_NAMES[k]: v for k, v in d.items() if k in OLD_NAMES}, **{k: v for k, v in d.items() if k not in OLD_NAMES}}
        P, B = ren(P), ren(B)
    out = []
    for names, d in ((("Profit and loss", "Cash flow"), P), (("Balance sheet",), B)):
        o = {}
        for sec in names:
            for tag, _, total in FORMS[kind][sec]:
                try:
                    v = float(d[tag]) / CR
                except (KeyError, ValueError):
                    continue
                if v or total:
                    o[tag] = round(v, 4)
        out.append(o)
    return out[0], out[1]


def _get(d: Dict[str, float]):
    return lambda *names: sum(d.get(n) or 0.0 for n in names)


class Unusable(ValueError):
    """The filing cannot feed a model; the message says why, in words a reader can use."""


def minority(P: Dict[str, float], B: Dict[str, float], pat: float, equity: float) -> float:
    """Profit that belongs to minority holders. Some companies type the whole profit on this line, so the balance sheet or the owners' line has to bear it out."""
    nci, own = P.get("ProfitOrLossAttributableToNonControllingInterests") or 0.0, P.get("ProfitOrLossAttributableToOwnersOfParent")
    if abs(B.get("NonControllingInterest") or 0.0) > 0.001 * abs(equity):
        return nci
    return nci if own is not None and abs(own + nci - pat) <= 0.01 * abs(pat) and abs(own) >= 0.5 * abs(pat) else 0.0


def ordinary(P: Dict[str, float], B: Dict[str, float]) -> Tuple[Dict[str, float], List[Tuple[str, float, float]]]:
    """Companies that report under Ind AS schedule III. Returns the line items and the tie-outs (label, ours, reported)."""
    p, b = _get(P), _get(B)
    if not B or b("Assets") <= 0:
        raise Unusable("the filing has no balance sheet")
    if "RevenueFromOperations" not in P:
        raise Unusable("the filing has no profit and loss account for the full year")
    if P["RevenueFromOperations"] < 1:
        raise Unusable("it sold nothing" if P["RevenueFromOperations"] <= 0 else "it sold less than ₹1 crore")
    rev, assets, equity = p("RevenueFromOperations"), b("Assets"), b("Equity")
    if "Equity" not in B:
        equity = b("EquityAttributableToOwnersOfParent", "NonControllingInterest") or b("EquityShareCapital", "OtherEquity")
    goods = p("CostOfMaterialsConsumed", "PurchasesOfStockInTrade", "ChangesInInventoriesOfFinishedGoodsWorkInProgressAndStockInTrade")
    other, staff = p("OtherExpenses"), p("EmployeeBenefitExpense")
    pat = p("ProfitLossForPeriod") or p("ProfitBeforeTax", "ProfitLossFromDiscontinuedOperationsAfterTax", "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod") - p("TaxExpense")
    dep, fin, oth, tax = p("DepreciationDepletionAndAmortisationExpense"), p("FinanceCosts"), p("OtherIncome"), p("TaxExpense")
    assoc = p("ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod")
    # everything below ordinary profit in one line: one-offs, discontinued businesses, regulated tariffs. A charge is positive.
    one_off = (rev - goods - other - staff - dep + oth - fin + assoc - tax) - pat
    named = -p("ExceptionalItemsBeforeTax") - p("ProfitLossFromDiscontinuedOperationsAfterTax") - p(
        "NetMovementInRegulatoryDeferralAccountBalancesRelatedToProfitOrLossAndTheRelatedDeferredTaxMovement")

    cash, bank, cur_inv = b("CashAndCashEquivalents"), b("BankBalanceOtherThanCashAndCashEquivalents"), b("CurrentInvestments")
    rec = b("TradeReceivablesCurrent", "TradeReceivablesNoncurrent")
    ppe = b("PropertyPlantAndEquipment", "CapitalWorkInProgress", "OtherIntangibleAssets", "IntangibleAssetsUnderDevelopment", "InvestmentProperty",
            "BiologicalAssetsOtherThanBearerPlants")
    inv, stock, good, assoc_bs = b("NoncurrentInvestments") + cur_inv + bank, b("Inventories"), b("Goodwill"), b("InvestmentsAccountedForUsingEquityMethod")
    cur_a, cur_l = b("CurrentAssets"), b("CurrentLiabilities")
    pay_c, pay_n = b("TradePayablesCurrent"), b("TradePayablesNoncurrent")
    st, lt, nc_fin = b("BorrowingsCurrent"), b("BorrowingsNoncurrent"), b("OtherNoncurrentFinancialLiabilities")
    oca = cur_a - cash - bank - cur_inv - b("TradeReceivablesCurrent") - stock
    onca = assets - (cash + inv + rec + stock + oca + ppe + good + assoc_bs)
    ocl = cur_l - st - pay_c
    oncl = assets - equity - (pay_c + pay_n + ocl + st + lt + nc_fin)
    if cur_a <= 0 and cur_l <= 0:
        raise Unusable("the balance sheet was not split into current and long-term items")

    cfo = p("CashFlowsFromUsedInOperatingActivities")
    cfi, cff = p("CashFlowsFromUsedInInvestingActivities"), p("CashFlowsFromUsedInFinancingActivities")
    capex = p("PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities", "PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities",
              "PurchaseOfIntangibleAssetsUnderDevelopment")
    prop = p("PurchaseOfInvestmentPropertyClassifiedAsInvestingActivities")     # many type purchases of mutual funds on this line
    capex += prop if abs(prop) <= b("InvestmentProperty") else 0.0
    borrow = p("ProceedsFromBorrowingsClassifiedAsFinancingActivities", "ProceedsFromIssuingDebenturesNotesBondsEtc") - p("RepaymentsOfBorrowingsClassifiedAsFinancingActivities")
    div = p("DividendsPaidClassifiedAsFinancingActivities")
    items = dict(revenue=rev, cogs=goods, sga=other + staff, depreciation=dep, other_income=oth, interest_expense=fin, share_of_associates=assoc,
                 exceptional_items=one_off, tax_expense=tax, nci_share_of_profit=minority(P, B, pat, equity),
                 cash=cash, investments=inv, receivables=rec, inventory=stock, other_current_assets=oca, net_ppe=ppe, goodwill=good, investments_in_associates=assoc_bs,
                 other_noncurrent_assets=onca, payables=pay_c + pay_n, other_current_liabilities=ocl, short_term_debt=st, long_term_debt=lt, lease_liabilities=nc_fin,
                 other_noncurrent_liabilities=oncl, equity=equity, minority_interest=b("NonControllingInterest"),
                 cfo=cfo, capex=abs(capex), cfi=cfi, cff=cff, net_borrowings=borrow, dividends_paid=abs(div), staff=staff, other_opex=other, being_built=b("CapitalWorkInProgress", "IntangibleAssetsUnderDevelopment"))
    ties = [("Assets equal equity and liabilities", b("EquityAndLiabilities"), assets),
            ("Profit rebuilt line by line", pat - (one_off - named), pat),
            ("Equity and all liabilities", equity + b("Liabilities") if "Liabilities" in B else assets, assets)]
    chg = p("IncreaseDecreaseInCashAndCashEquivalentsBeforeEffectOfExchangeRateChanges")
    if cfo or cfi or cff:
        ties.append(("Three cash flows add up to the change in cash", cfo + cfi + cff, chg or p("IncreaseDecreaseInCashAndCashEquivalents")))
    return items, ties


def lender(kind: str, P: Dict[str, float], B: Dict[str, float]) -> Tuple[Dict[str, Optional[float]], List[Tuple[str, float, float]]]:
    """Banks, NBFCs and insurers. Common lines first (net worth, profit, assets), then what each kind reports."""
    p, b = _get(P), _get(B)
    if not B:
        raise Unusable("the filing has no balance sheet")
    ties: List[Tuple[str, float, float]] = []
    if kind == "bank":
        pat = p("ProfitLossAfterTaxesMinorityInterestAndShareOfProfitLossOfAssociates") or p("ProfitLossForThePeriod")
        eq, ta = b("Capital", "ReservesAndSurplus"), b("CapitalAndLiabilities") or b("Assets")
        inc = p("InterestEarned", "OtherIncome")
        it = dict(income=inc, interest_income=p("InterestEarned"), finance_cost=p("InterestExpended"), other_income=p("OtherIncome"), opex=p("OperatingExpenses"),
                  provisions=p("ProvisionsOtherThanTaxAndContingencies"), pbt=p("ProfitLossFromOrdinaryActivitiesBeforeTax"), loans=b("Advances"), investments=b("Investments"),
                  deposits=b("Deposits"), borrowings=b("Borrowings"))
        ties += [("Assets equal capital and liabilities", b("Capital", "ReservesAndSurplus", "MinorityInterest", "Deposits", "Borrowings", "OtherLiabilitiesAndProvisions", "EmployeesStockOptionsOutstanding", "MoneyReceivedAgainstShareWarrants", "ShareApplicationMoneyPendingAllotment"), ta),
                 ("Interest and other income less costs is operating profit", inc - it["finance_cost"] - it["opex"], p("OperatingProfitBeforeProvisionAndContingencies"))]
    elif kind == "nbfc":
        pat = p("ProfitOrLossAttributableToOwnersOfParent") or p("ProfitLossForPeriod")
        eq = b("EquityAttributableToOwnersOfParent") or b("EquityShareCapital", "OtherEquity") or b("Equity")
        ta = b("Assets") or b("EquityAndLiabilities")
        it = dict(income=p("RevenueFromOperations", "OtherIncome"), interest_income=p("InterestEarned"), finance_cost=p("FinanceCosts"), other_income=p("OtherIncome"),
                  opex=p("EmployeeBenefitExpense", "OtherExpenses", "FeesAndCommissionExpense", "DepreciationDepletionAndAmortisationExpense"), provisions=p("ImpairmentOnFinancialInstruments"),
                  pbt=p("ProfitBeforeTax"), loans=b("Loans"), investments=b("Investments"), deposits=b("Deposits"), borrowings=b("Borrowings", "DebtSecurities", "SubordinatedLiabilities"))
        ties += [("Assets equal equity and liabilities", b("EquityAndLiabilities") or ta, ta)]
    elif kind == "life":
        pat = p("ProfitLossAfterTaxAndExtraordinaryItems") or p("ProfitLossAfterTaxBeforeExtraordinaryItems")
        eq, ta = b("ShareholdersFunds"), b("ApplicationOfFunds") or b("SourcesOfFunds")
        it = dict(income=p("NetPremiumIncome", "IncomeFromInvestmentsNet"), premium=p("GrossPremiumIncome"), new_premium=p("IncomeFirstYearPremium", "IncomeSinglePremium"), claims=p("BenefitsPaidNet"),
                  opex=p("ExpensesOfManagement"), pbt=p("ProfitLossBeforeTax"), investments=b("InvestmentsShareholders", "InvestmentsPolicyholders", "AssetsHeldToCoverLinkLiabilities"))
        ties += [("Sources of funds equal their application", b("SourcesOfFunds"), ta)]
    else:
        pat = p("ProfitLossAfterTax")
        eq, ta = b("ShareCapital", "ReservesAndSurplus") - b("DebitBalanceInProfitAndLossAccountShareholdersAccount"), b("ApplicationOfFunds") or b("SourcesOfFunds")   # the total is often filed net of other things
        it = dict(income=p("PremiumEarned", "IncomeFromInvestmentsNet") , premium=p("GrossPremiumsWritten"), earned=p("PremiumEarned"), claims=p("IncurredClaims"),
                  opex=p("OperatingExpensesRelatedToInsuranceBusiness", "NetCommission"), pbt=p("ProfitOrLossBeforeTax"), investments=b("InvestmentsShareholders", "InvestmentsPolicyholders") or b("InvestmentsShareholderFund", "InvestmentsPolicyholdersFund"))
    it.update(pat=pat, equity=eq, total_assets=ta, one_off=p("BargainPurchaseGain"))
    if not eq:
        raise Unusable("the filing does not show net worth")
    return it, ties
