from common import year
U = {"26": "https://www.mcxindia.com/docs/default-source/investor-relations/agm-document/mcx-annual-report.pdf",
     "24": "https://www.mcxindia.com/docs/default-source/investor-relations/annual-report/mcx-annual-report-fy-2023-24d241e1c2-38b7-48cb-aa27-592655726093.pdf",
     "22": "https://www.mcxindia.com/docs/default-source/about-us/annual-report-fy-2021-22_final_revised5f47b24757fb64e3bdfdff00007acb35.pdf"}
D = lambda **k: k
# members' money (trading margins, security deposits, application money, settlement bankers' deposits) is counted as debt, with the Core SGF
# and the members' base capital on the long-term side: the cash behind them is not the shareholders'. Deposits over 12 months count as investments.
YEARS = [
 year("2022-03-31", U["22"], "Annual report 2021-22, consolidated financial statements", 0.01,
      D(rev=36681, oi=6650, emp=8000, fin=24, dep=2270, oth=6397 + 2050 + 4016, exc=-2043, assoc=-127, pbt=18405, tax=4059, pat=14345,
        cfo=39130, capex=8198, cfi=-14219, lease=76, intp=13, div=14076, cff=-14165, dcash=10746),
      D(ppe=13669 + 75, cwip=4337, intang=1902, iaud=5142, eqm=1241, ncinv=43159 + 19916, oncfa=21971 - 19916, ctax=5966, onca=344,
        curinv=71349, tr=1147, cash=13836, bank=83710, ocfa=9983, oca=2223, esc=5100, oe=136711,
        oncl=5274 + 52559, nclease=46, dtl=984, provnc=274, tp=4 + 2637, clease=40, cborr=53966 + 3732 + 48 + 1800, ocfl=64290 - 59546, ocl=11783, provc=239, ctl=113),
      dict(nca=97806, ca=182248, assets=280054, eq=141811, ncl=6578 + 52559, cl=79106, exp=22757)),
 year("2023-03-31", U["24"], "Annual report 2023-24, consolidated financial statements (the year before, as shown there)", 0.01,
      D(rev=51351, oi=6766, emp=9190, fin=21, dep=2159, oth=19606 + 2703 + 4883, assoc=-498, pbt=19057, tax=4160, pat=14897,
        cfo=14142, capex=7127, cfi=-808, lease=69, intp=5, div=8874, cff=-8948, dcash=4386),
      D(ppe=12990 + 150, cwip=5187, intang=1878, iaud=11666, eqm=3831, ncinv=80582 + 15728, oncfa=16796 - 15728, dta=43, ctax=6087, onca=471,
        curinv=20240, tr=1464, cash=18108, bank=99678, ocfa=9829, oca=13275, esc=5100, oe=142830,
        oncl=5250 + 58976, nclease=113, provnc=246, tp=33 + 2102, clease=42, cborr=63554 + 3946 + 26 + 1800, ocfl=75836 - 69326, ocl=10996, provc=283, ctl=468),
      dict(nca=139681, ca=162594, assets=302275, eq=147930, ncl=5609 + 58976, cl=89760, exp=38562)),
 year("2024-03-31", U["24"], "Annual report 2023-24, consolidated financial statements", 0.01,
      D(rev=68355, oi=7539, emp=11233, fin=27, dep=3593, oth=39288 + 3223 + 2452 + 5728, assoc=-152, pbt=10198, tax=1887, pat=8311,
        cfo=52091, capex=14323, cfi=-42430, lease=78, intp=4, div=9736, cff=-9818, dcash=-157),
      D(ppe=18396 + 144, cwip=794, intang=19401, iaud=793, eqm=3712, ncinv=56541 + 82001, oncfa=86198 - 82001, ctax=9709, onca=154,
        curinv=31142, tr=6791, cash=17951, bank=78612, ocfa=5114, oca=5427, esc=5100, oe=132747,
        oncl=5373 + 78056, nclease=91, dtl=819, provnc=278, tp=138 + 6020, clease=75, cborr=91770 + 4902 + 26 + 2300, ocfl=102535 - 98998, ocl=9573, provc=73),
      dict(nca=195842, ca=145037, assets=340879, eq=137847, ncl=6561 + 78056, cl=118417, exp=65544)),
 year("2025-03-31", U["26"], "Annual report 2025-26, consolidated financial statements (the year before, as shown there)", 1,
      D(rev=1112.66, oi=96.20, emp=144.25, fin=0.45, dep=63.75, oth=69.42 + 92.70 + 79.45 + 61.53, assoc=2.09, pbt=699.40, tax=139.36, pat=560.04,
        cfo=950.13, capex=95.90, cfi=-750.83, lease=0.96, intp=0.28, div=38.96, cff=-40.20, dcash=159.10),
      D(ppe=223.76 + 0.82, cwip=6.12, intang=187.22, iaud=12.15, eqm=60.24, ncinv=813.84 + 329.92, oncfa=343.01 - 329.92, ctax=15.90, onca=1.39,
        curinv=527.18, tr=28.86, cash=338.61, bank=1563.06, ocfa=160.18, oca=42.83, esc=51.00, oe=1833.40,
        oncl=58.02 + 930.14, nclease=0.31, dtl=26.27, provnc=3.49, tp=0.88 + 84.75, clease=0.70, cborr=1054.56 + 48.32 + 0.26 + 23.00, ocfl=1180.78 - 1126.14, ocl=152.53, provc=2.90),
      dict(nca=1664.45, ca=2660.72, assets=4325.17, eq=1884.40, ncl=88.09 + 930.14, cl=1422.54, exp=511.55)),
 year("2026-03-31", U["26"], "Annual report 2025-26, consolidated financial statements", 1,
      D(rev=2302.00, oi=127.05, emp=180.11, fin=0.36, dep=78.04, oth=107.96 + 104.74 + 163.73 + 98.88, assoc=-4.90, pbt=1690.33, tax=358.78, pat=1331.55,
        cfo=3034.72, capex=72.34, cfi=-2399.10, lease=1.40, intp=0.07, div=153.00, cff=-154.47, dcash=481.15),
      D(ppe=232.66 + 4.47, cwip=28.00, intang=179.69, iaud=2.61, eqm=59.97, ncinv=1508.96 + 1297.65, oncfa=1332.33 - 1297.65, onca=0.10,
        curinv=1380.37, tr=63.98, cash=819.76, bank=1717.14, ocfa=104.27, oca=66.32, esc=51.00, oe=2796.94,
        oncl=68.76 + 1367.29, nclease=3.83, dtl=38.70, provnc=4.37, tp=3.50 + 189.41, clease=0.93, cborr=2301.13 + 47.82 + 0.26 + 23.00, ocfl=2459.31 - 2372.21, ocl=451.51, provc=3.88, ctl=61.20),
      dict(nca=3348.79, ca=4151.84, assets=7500.63, eq=2847.94, ncl=115.66 + 1367.29, cl=3169.74, exp=733.82)),
]
NOTE = ("Built by hand from MCX's annual reports (consolidated), as its results are filed with BSE, not with the NSE. Money the exchange holds for others is counted as debt, "
        "because the cash behind it is not the shareholders': members' trading margins and deposits (₹2,372 crore in FY26) on the short-term borrowings line, and the "
        "Core Settlement Guarantee Fund (₹1,367 crore) with members' base capital on the long-term line. Bank deposits of over a year count as investments.")
