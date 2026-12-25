"""Turn figures read off an annual report into the NSE form's lines. Every total is rebuilt from its parts, then checked against the printed one."""
PL = ["rev", "oi", "mat", "pur", "chg", "emp", "fin", "dep", "oth", "exc", "pbt", "tax", "pat", "cfo", "capex", "cfi", "lease", "intp", "div", "cff", "dcash"]
BS = ["ppe", "cwip", "iprop", "intang", "iaud", "good", "ncinv", "oncfa", "dta", "onca", "ctax", "inv", "curinv", "tr", "cash", "bank", "ocfa", "oca",
      "esc", "oe", "nclease", "ncborr", "provnc", "dtl", "oncl", "clease", "cborr", "tp", "ocfl", "ocl", "provc", "ctl"]


def year(end, url, doc, scale, p, b, printed):
    p = {k: round(v * scale, 2) for k, v in p.items()}
    b = {k: round(v * scale, 2) for k, v in b.items()}
    g = lambda d, k: d.get(k, 0.0)
    exp = round(sum(g(p, k) for k in ("mat", "pur", "chg", "emp", "fin", "dep", "oth")), 2)
    pre = round(g(p, "rev") + g(p, "oi") - exp, 2)
    assert abs(pre + g(p, "exc") + g(p, "assoc") - p["pbt"]) < 0.11, (end, "pbt", pre, p["pbt"])
    assert abs(p["pbt"] - p["tax"] - p["pat"]) < 0.11, (end, "pat")
    assert abs(p["cfo"] + p["cfi"] + p["cff"] - p["dcash"]) < 0.11, (end, "cash")
    P = {"RevenueFromOperations": p["rev"], "OtherIncome": g(p, "oi"), "Income": round(p["rev"] + g(p, "oi"), 2), "CostOfMaterialsConsumed": g(p, "mat"),
         "PurchasesOfStockInTrade": g(p, "pur"), "ChangesInInventoriesOfFinishedGoodsWorkInProgressAndStockInTrade": g(p, "chg"), "EmployeeBenefitExpense": g(p, "emp"),
         "FinanceCosts": g(p, "fin"), "DepreciationDepletionAndAmortisationExpense": g(p, "dep"), "OtherExpenses": g(p, "oth"), "Expenses": exp,
         "ProfitBeforeExceptionalItemsAndTax": pre, "ExceptionalItemsBeforeTax": g(p, "exc"),
         "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod": g(p, "assoc"), "ProfitBeforeTax": p["pbt"], "TaxExpense": p["tax"], "ProfitLossForPeriod": p["pat"],
         "CashFlowsFromUsedInOperatingActivities": p["cfo"], "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities": p["capex"],
         "CashFlowsFromUsedInInvestingActivities": p["cfi"], "PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities": g(p, "lease"),
         "InterestPaidClassifiedAsFinancingActivities": g(p, "intp"), "DividendsPaidClassifiedAsFinancingActivities": g(p, "div"),
         "CashFlowsFromUsedInFinancingActivities": p["cff"], "IncreaseDecreaseInCashAndCashEquivalentsBeforeEffectOfExchangeRateChanges": p["dcash"],
         "IncreaseDecreaseInCashAndCashEquivalents": p["dcash"]}
    P = {k: v for k, v in P.items() if v or k not in ("ExceptionalItemsBeforeTax", "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod")}
    nca = round(sum(g(b, k) for k in ("ppe", "cwip", "iprop", "intang", "iaud", "good", "eqm", "ncinv", "oncfa", "dta", "onca", "ctax")), 2)
    ca = round(sum(g(b, k) for k in ("inv", "curinv", "tr", "cash", "bank", "ocfa", "oca")), 2)
    eq = round(b["esc"] + b["oe"], 2)
    ncl = round(sum(g(b, k) for k in ("nclease", "ncborr", "provnc", "dtl", "oncl")), 2)
    cl = round(sum(g(b, k) for k in ("clease", "cborr", "tp", "ocfl", "ocl", "provc", "ctl")), 2)
    got = {"nca": nca, "ca": ca, "assets": round(nca + ca, 2), "eq": eq, "ncl": ncl, "cl": cl, "el": round(eq + ncl + cl, 2), "exp": exp}
    for k, v in printed.items():
        assert abs(got[k] - round(v * scale, 2)) < 0.11, (end, k, got[k], v * scale)
    assert abs(got["assets"] - got["el"]) < 0.11, (end, "balance")
    B = {"PropertyPlantAndEquipment": g(b, "ppe"), "CapitalWorkInProgress": g(b, "cwip"), "InvestmentProperty": g(b, "iprop"), "Goodwill": g(b, "good"),
         "OtherIntangibleAssets": g(b, "intang"), "IntangibleAssetsUnderDevelopment": g(b, "iaud"), "NoncurrentInvestments": g(b, "ncinv"), "InvestmentsAccountedForUsingEquityMethod": g(b, "eqm"),
         "OtherNoncurrentFinancialAssets": g(b, "oncfa"), "DeferredTaxAssetsNet": g(b, "dta"), "OtherNoncurrentAssets": round(g(b, "onca") + g(b, "ctax"), 2),
         "NoncurrentAssets": nca, "Inventories": g(b, "inv"), "CurrentInvestments": g(b, "curinv"), "TradeReceivablesCurrent": g(b, "tr"),
         "CashAndCashEquivalents": g(b, "cash"), "BankBalanceOtherThanCashAndCashEquivalents": g(b, "bank"), "OtherCurrentFinancialAssets": g(b, "ocfa"),
         "OtherCurrentAssets": g(b, "oca"), "CurrentAssets": ca, "Assets": got["assets"], "EquityShareCapital": b["esc"], "OtherEquity": b["oe"],
         "EquityAttributableToOwnersOfParent": eq, "Equity": eq, "BorrowingsNoncurrent": g(b, "ncborr"),
         "OtherNoncurrentFinancialLiabilities": round(g(b, "nclease") + g(b, "oncl"), 2), "ProvisionsNoncurrent": g(b, "provnc"), "DeferredTaxLiabilitiesNet": g(b, "dtl"),
         "NoncurrentLiabilities": ncl, "BorrowingsCurrent": g(b, "cborr"), "TradePayablesCurrent": g(b, "tp"), "OtherCurrentFinancialLiabilities": round(g(b, "ocfl") + g(b, "clease"), 2),
         "OtherCurrentLiabilities": g(b, "ocl"), "ProvisionsCurrent": g(b, "provc"), "CurrentTaxLiabilities": g(b, "ctl"), "CurrentLiabilities": cl,
         "Liabilities": round(ncl + cl, 2), "EquityAndLiabilities": got["el"]}
    B = {k: v for k, v in B.items() if v or k in ("Equity", "Assets")}
    return {"end": end, "url": url, "doc": doc, "days": 365, "aud": "A", "P": P, "B": B}
