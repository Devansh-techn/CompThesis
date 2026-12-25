from common import year
U = {"26": "https://www.hawkinscookers.com/download/annualreport_2025-26.pdf",
     "25": "https://www.hawkinscookers.com/download/annualreport_2024-25.pdf",
     "24": "https://www.hawkinscookers.com/download/annualreport_2023-24.pdf"}
S = 0.01   # the reports are in ₹ lakh (printed as 1252,92.73 for 125,292.73 lakh)
D = lambda **k: k
# It has no subsidiary. The fixed deposits it takes from the public are its borrowings, as the company shows them; its own deposits with banks
# stay on the bank balances line. Finance costs paid are counted as interest paid.
YEARS = [
 year("2023-03-31", U["24"], "Annual report 2023-24, financial statements (the year before, as shown there)", S,
      D(rev=100579.50, oi=416.00, mat=40464.48, pur=10521.48, chg=153.84, emp=11273.53, fin=486.31, dep=771.96, oth=24632.80, pbt=12691.09, tax=3287.53 - 74.15, pat=9477.71,
        cfo=9226.51, capex=2014.55, cfi=-4746.87, intp=333.47, div=3208.60, cff=-3324.81, dcash=1154.83),
      D(ppe=6601.99, cwip=215.95, intang=15.28, ncinv=0.25, oncfa=779.34, ctax=296.08, dta=113.80, onca=556.08,
        inv=16956.37, tr=4741.56, cash=1144.31, bank=8710.34, ocfa=237.07, oca=5669.81,
        esc=528.78, oe=27084.25, ncborr=2077.63, oncl=124.97, provnc=843.92,
        cborr=2153.52, tp=1659.36 + 4388.55, ocfl=3936.55, ocl=2876.28, provc=364.41),
      dict(nca=8578.77, ca=37459.45, assets=46038.22, eq=27613.04, ncl=3046.52, cl=15378.67, exp=88304.41)),
 year("2024-03-31", U["25"], "Annual report 2024-25, financial statements (the year before, as shown there)", S,
      D(rev=102414.97, oi=1058.36, mat=35362.55, pur=12118.30, chg=1818.70, emp=11569.31, fin=455.02, dep=868.39, oth=26526.15, pbt=14754.92, tax=3759.00 + 12.33, pat=10983.60,
        cfo=17425.99, capex=2564.88, cfi=-10355.49, intp=589.30, div=5324.03, cff=-7007.27, dcash=63.22),
      D(ppe=7195.46, cwip=1188.22, intang=11.87, ncinv=0.25, oncfa=445.84, ctax=315.17, dta=88.29, onca=684.15,
        inv=14045.67, tr=4770.81, cash=1206.21, bank=17628.87, ocfa=490.93, oca=4548.34,
        esc=528.78, oe=32819.24, ncborr=1347.56, oncl=51.27, provnc=895.69,
        cborr=1788.33, tp=2383.90 + 4488.53, ocfl=4983.14, ocl=2801.00, provc=329.91, ctl=202.75),
      dict(nca=9929.26, ca=42690.84, assets=52620.10, eq=33348.02, ncl=2294.52, cl=16977.56, exp=88718.41)),
 year("2025-03-31", U["26"], "Annual report 2025-26, financial statements (the year before, as shown there)", S,
      D(rev=111575.66, oi=1352.86, mat=42387.90, pur=11814.15, chg=-531.96, emp=12249.80, fin=290.31, dep=1029.16, oth=30201.86, pbt=15487.30, tax=3899.13 + 118.90, pat=11469.27,
        cfo=10191.25, capex=3273.87, cfi=-2745.71, intp=396.92, div=6357.30, cff=-7577.48, dcash=-131.95),
      D(ppe=8432.04, cwip=2245.13, intang=45.98, ncinv=0.25, oncfa=936.04, ctax=443.25, dta=18.97, onca=625.93,
        inv=15016.63, tr=6099.88, cash=1074.26, bank=17900.06, ocfa=592.71, oca=4959.61,
        esc=528.78, oe=37795.72, ncborr=1625.45, oncl=76.56, provnc=830.86,
        cborr=687.18, tp=3458.73 + 4450.94, ocfl=5142.97, ocl=3439.08, provc=273.02, ctl=81.45),
      dict(nca=12747.59, ca=45643.14, assets=58390.73, eq=38324.50, ncl=2532.87, cl=17533.36, exp=97441.22)),
 year("2026-03-31", U["26"], "Annual report 2025-26, financial statements", S,
      D(rev=125292.73, oi=1297.90, mat=48651.54, pur=14386.23, chg=-1383.77, emp=12862.72, fin=352.88, dep=1359.61, oth=32699.74, pbt=17661.68, tax=4463.00 + 79.85, pat=13118.83,
        cfo=8759.34, capex=3937.88, cfi=-1705.39, intp=310.78, div=6874.16, cff=-6558.76, dcash=495.19),
      D(ppe=11997.55, cwip=1194.98, intang=68.94, ncinv=0.25, oncfa=543.14, ctax=421.74, onca=668.89,
        inv=19296.57, tr=5760.91, cash=1569.45, bank=17522.66, ocfa=454.39, oca=9322.46,
        esc=528.78, oe=43995.81, ncborr=2041.62, oncl=105.26, provnc=792.95, dtl=45.88,
        cborr=897.19, tp=3705.41 + 5939.00, ocfl=5572.98, ocl=4549.33, provc=270.47, ctl=377.22),
      dict(nca=14895.48, ca=53926.44, assets=68821.92, eq=44524.59, ncl=2985.72, cl=21311.60, exp=108928.95)),
]
NOTE = ("Built by hand from Hawkins Cookers' annual reports (in ₹ lakh, shown here in crore), as its results are filed with BSE, not with the NSE. It has no subsidiary. "
        "The fixed deposits it takes from the public are counted as its borrowings, as the company shows them; its own deposits with banks (₹175 crore at March 2026) "
        "stay with bank balances.")
