# Abbott India, standalone (it has no subsidiaries), from its annual reports. ₹ crore.
AR26 = "https://www.abbott.co.in/content/dam/corp/abbott/en-ind/pdf/financials/2025-26-Annual-Report.pdf"
AR24 = "https://www.abbott.co.in/content/dam/corp/abbott/en-ind/pdf/financials/2023-24-Annual-Report.pdf"
AR22 = "https://www.abbott.co.in/content/dam/corp/abbott/en-ind/pdf/financials/2021-22-Annual-Report.pdf"
def yr(end, url, doc, p, b):
    (rev, oi, mat, pur, chg, emp, fin, dep, oth, pbt, tax, pat, cfo, capex, cfi, lease, intp, div, cff, dcash) = p
    (ppe, rou, cwip, intang, oncfa, ncdep, dta, onca, ntax, inv, tr, cash, bank, curdep, ocfa, oca, held, esc, oe, nclease, provnc, tpm, tpo, ocfl, clease, ocl, provc, ctl) = b
    P = {"RevenueFromOperations": rev, "OtherIncome": oi, "Income": round(rev + oi, 2), "CostOfMaterialsConsumed": mat, "PurchasesOfStockInTrade": pur,
         "ChangesInInventoriesOfFinishedGoodsWorkInProgressAndStockInTrade": chg, "EmployeeBenefitExpense": emp, "FinanceCosts": fin,
         "DepreciationDepletionAndAmortisationExpense": dep, "OtherExpenses": oth, "Expenses": round(mat + pur + chg + emp + fin + dep + oth, 2),
         "ProfitBeforeExceptionalItemsAndTax": pbt, "ProfitBeforeTax": pbt, "TaxExpense": tax, "ProfitLossForPeriod": pat,
         "CashFlowsFromUsedInOperatingActivities": cfo, "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities": capex,
         "CashFlowsFromUsedInInvestingActivities": cfi, "PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities": lease,
         "InterestPaidClassifiedAsFinancingActivities": intp, "DividendsPaidClassifiedAsFinancingActivities": div,
         "CashFlowsFromUsedInFinancingActivities": cff, "IncreaseDecreaseInCashAndCashEquivalentsBeforeEffectOfExchangeRateChanges": dcash,
         "IncreaseDecreaseInCashAndCashEquivalents": dcash}
    nca = round(ppe + rou + cwip + intang + oncfa + ncdep + dta + onca + ntax, 2)
    ca = round(inv + tr + cash + bank + curdep + ocfa + oca + held, 2)
    ncl = round(nclease + provnc, 2)
    cl = round(clease + tpm + tpo + ocfl + ocl + provc + ctl, 2)
    B = {"PropertyPlantAndEquipment": round(ppe + rou, 2), "CapitalWorkInProgress": cwip, "OtherIntangibleAssets": intang, "NoncurrentInvestments": ncdep,
         "OtherNoncurrentFinancialAssets": oncfa, "DeferredTaxAssetsNet": dta, "OtherNoncurrentAssets": round(onca + ntax, 2), "NoncurrentAssets": nca,
         "Inventories": inv, "CurrentInvestments": curdep, "TradeReceivablesCurrent": tr, "CashAndCashEquivalents": cash, "BankBalanceOtherThanCashAndCashEquivalents": bank,
         "OtherCurrentFinancialAssets": ocfa, "OtherCurrentAssets": round(oca + held, 2), "CurrentAssets": ca, "Assets": round(nca + ca, 2),
         "EquityShareCapital": esc, "OtherEquity": oe, "EquityAttributableToOwnersOfParent": round(esc + oe, 2), "Equity": round(esc + oe, 2),
         "OtherNoncurrentFinancialLiabilities": nclease, "ProvisionsNoncurrent": provnc, "NoncurrentLiabilities": ncl, "TradePayablesCurrent": round(tpm + tpo, 2),
         "OtherCurrentFinancialLiabilities": round(ocfl + clease, 2), "OtherCurrentLiabilities": ocl, "ProvisionsCurrent": provc, "CurrentTaxLiabilities": ctl,
         "CurrentLiabilities": cl, "Liabilities": round(ncl + cl, 2), "EquityAndLiabilities": round(esc + oe + ncl + cl, 2)}
    return {"end": end, "url": url, "doc": doc, "days": 365, "aud": "A", "P": P, "B": B}

YEARS = [
 yr("2022-03-31", AR22, "Annual report 2021-22, financial statements",
    (4919.27, 77.21, 495.46, 2184.03, -22.28, 579.46, 19.10, 66.10, 594.88, 1079.73, 281.03, 798.70, 947.66, 44.07, -395.84, 52.32, 0.70, 584.36, -637.38, -85.56),
    (123.19, 139.18, 0.66, 8.63, 43.15, 0, 16.96, 3.93, 35.38, 687.82, 288.16, 132.71, 2616.51, 0, 72.25, 55.59, 0, 21.25, 2798.54, 108.74, 92.40, 32.29, 857.16, 73.18, 42.95, 57.89, 127.86, 11.86)),
 yr("2023-03-31", AR24, "Annual report 2023-24, financial statements (the year before, as shown there)",
    (5348.73, 154.15, 558.61, 2350.36, 66.09, 563.59, 15.99, 69.97, 604.45, 1273.82, 324.41, 949.41, 893.39, 34.11, -147.71, 53.87, 0.49, 584.36, -638.72, 106.96),
    (130.23, 99.16, 3.66, 7.52, 85.07, 1137.00, 16.93, 1.55, 49.28, 648.85, 318.80, 239.67, 1697.39, 0, 68.63, 51.77, 0, 21.25, 3167.29, 67.49, 93.46, 24.57, 867.42, 77.99, 45.68, 53.63, 126.19, 10.54)),
 yr("2024-03-31", AR24, "Annual report 2023-24, financial statements",
    (5848.91, 248.27, 565.67, 2647.21, 7.73, 576.58, 12.45, 71.17, 598.62, 1617.75, 416.53, 1201.22, 1212.81, 48.33, -416.03, 53.91, 0.20, 690.60, -744.71, 52.07),
    (147.19, 71.09, 10.11, 6.66, 150.52, 1506.00, 15.85, 1.01, 39.22, 619.58, 319.11, 291.74, 1842.75, 0, 94.56, 78.10, 0, 21.25, 3677.64, 36.76, 115.12, 41.11, 961.58, 74.85, 46.47, 70.47, 136.78, 11.46)),
 yr("2025-03-31", AR26, "Annual report 2025-26, financial statements (the year before, as shown there)",
    (6409.15, 275.58, 621.12, 3056.34, -180.68, 587.54, 11.43, 71.80, 630.23, 1886.95, 472.51, 1414.44, 1011.84, 52.60, 182.18, 46.85, 7.10, 871.22, -925.17, 268.85),
    (133.61, 195.91, 18.08, 6.46, 84.38, 672.00, 14.96, 3.85, 24.67, 882.04, 380.23, 560.59, 1065.61, 1506.00, 275.83, 69.57, 23.52, 21.25, 4211.90, 157.75, 119.22, 30.91, 1026.95, 80.87, 38.92, 41.88, 168.01, 19.65)),
 yr("2026-03-31", AR26, "Annual report 2025-26, financial statements",
    (6929.05, 288.14, 613.88, 3164.23, -85.29, 668.82, 24.99, 75.96, 675.33, 2079.27, 527.25, 1552.02, 1319.24, 40.92, -371.38, 38.64, 18.14, 1009.34, -1066.12, -118.26),
    (162.21, 165.33, 5.51, 3.78, 169.60, 2178.00, 25.97, 1.09, 19.75, 947.26, 361.73, 442.33, 1812.62, 0, 131.15, 75.60, 0, 21.25, 4752.94, 133.66, 117.51, 24.66, 1082.27, 88.62, 38.33, 28.84, 200.86, 12.99)),
]
# totals printed in the reports, to check every year against
PRINTED = {"2022-03-31": (3916.75, 371.08, 3853.04, 4224.12, 201.14, 1203.19), "2023-03-31": (4229.06, 1530.40, 3025.11, 4555.51, 160.95, 1206.02),
           "2024-03-31": (4479.43, 1947.65, 3245.84, 5193.49, 151.88, 1342.72), "2025-03-31": (4797.78, 1153.92, 4763.39, 5917.31, 276.97, 1407.19),
           "2026-03-31": (5137.92, 2731.24, 3770.69, 6501.93, 251.17, 1476.57)}
NOTE = ("Built by hand from Abbott India's annual reports, as its results are filed with BSE, not with the NSE. Right-of-use assets sit with plant. "
        "Term deposits held inside 'other financial assets' (₹2,178 crore in FY26, from the fair value note) are counted as investments, as they are cash in all but name.")
