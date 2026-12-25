from common import year
U = {"26": "https://www.nirlonltd.com/pdf/20252026/nirlon_annual_report_2025_26.pdf",
     "25": "https://www.nirlonltd.com/pdf/20242025/nirlon_annual_report_2024_25.pdf",
     "24": "https://bseindia.com/xml-data/corpfiling/AttachHis/25bb9f8e-2bf5-446b-b367-1928aa74f124.pdf"}
S = 0.01   # the reports are in ₹ lakh
D = lambda **k: k
# It has no subsidiary. Its offices are investment property, on their own line. Property management expenses, a line of their own in its
# accounts, are counted with other expenses. Tenants' security deposits stay on the other financial liabilities lines, where the company puts them.
YEARS = [
 year("2023-03-31", U["24"], "Annual report 2023-24, financial statements (the year before, as shown there)", S,
      D(rev=57264.80, oi=296.08, emp=502.11, fin=12568.10, dep=10277.58, oth=4459.55 + 6499.86, pbt=23253.68, tax=7462.00, pat=15791.68,
        cfo=37663.04, capex=8511.36, cfi=-9045.43, intp=9799.82, div=23430.70, cff=-36517.13, dcash=-7899.52),
      D(ppe=43.94, cwip=604.99, iprop=193177.13, oncfa=965.20, ctax=1293.82, onca=10059.87, tr=285.15, cash=1725.49, bank=574.17, ocfa=265.41, oca=1127.04,
        esc=9011.80, oe=31168.15, ncborr=114502.23, oncl=14698.98 + 5215.32, provnc=26.65, dtl=15302.61,
        tp=58.33 + 1607.89, ocfl=16035.71, ocl=2461.63, provc=11.79, ctl=21.12),
      dict(nca=206144.95, ca=3977.26, assets=210122.21, eq=40179.95, ncl=149745.79, cl=20196.47, exp=34307.20)),
 year("2024-03-31", U["25"], "Annual report 2024-25, financial statements (the year before, as shown there)", S,
      D(rev=60311.98, oi=423.56, emp=511.19, fin=12349.13, dep=5641.64, oth=5266.18 + 6814.07, pbt=30153.33, tax=9597.71, pat=20555.62,
        cfo=42476.26, capex=5495.00, cfi=-5067.88, intp=10310.00, div=23430.70, cff=-33740.70, dcash=3667.68),
      D(ppe=42.60, cwip=261.67, iprop=190953.54, oncfa=958.02, ctax=2842.81, onca=9738.98, tr=319.80, cash=5393.17, bank=702.05, ocfa=287.36, oca=1121.87,
        esc=9011.80, oe=28293.24, ncborr=114585.49, oncl=16895.53 + 4741.60, provnc=24.40, dtl=19631.99,
        tp=15.94 + 1318.52, ocfl=13755.90, ocl=2990.63, provc=21.25, ctl=1335.58),
      dict(nca=204797.62, ca=7824.25, assets=212621.87, eq=37305.04, ncl=155879.01, cl=19437.82, exp=30582.21)),
 year("2025-03-31", U["26"], "Annual report 2025-26, financial statements (the year before, as shown there)", S,
      D(rev=63607.48, oi=889.39, emp=600.73, fin=11702.55, dep=5633.16, oth=5863.47 + 6855.96, pbt=33841.00, tax=12022.15, pat=21818.85,
        cfo=48008.61, capex=4716.30, cfi=-3810.48, intp=9769.18, div=23430.70, cff=-33199.88, dcash=10998.25),
      D(ppe=41.27, cwip=895.13, iprop=186933.30, oncfa=963.78, ctax=7354.84, onca=7205.60, tr=381.68, cash=16391.42, bank=1002.18, ocfa=547.80, oca=2580.11,
        esc=9011.80, oe=26680.92, ncborr=114611.83, oncl=19320.00 + 4119.00, provnc=189.50, dtl=24849.70,
        cborr=26.31, tp=196.31 + 1933.28, ocfl=13724.75, ocl=2720.91, provc=108.10, ctl=6804.70),
      dict(nca=203393.92, ca=20903.19, assets=224297.11, eq=35692.72, ncl=163090.03, cl=25514.36, exp=30655.87)),
 year("2026-03-31", U["26"], "Annual report 2025-26, financial statements", S,
      D(rev=66917.12, oi=1415.15, emp=626.12, fin=10785.06, dep=5557.61, oth=6143.04 + 8026.10, pbt=37194.34, tax=7988.35 + 14.77 + 1543.56 - 6950.51, pat=34598.17,
        cfo=47748.42, capex=4353.73, cfi=-30918.73, intp=8795.07, div=23430.70, cff=-32225.77, dcash=-15396.08),
      D(ppe=39.94, cwip=702.28, iprop=183142.84, oncfa=812.21, ctax=339.29, onca=6139.40, tr=332.76, cash=995.34, bank=28782.65, ocfa=556.09, oca=3126.30,
        esc=9011.80, oe=37848.59, ncborr=114666.63, oncl=22061.00 + 2729.83, provnc=144.08, dtl=19442.82,
        cborr=23.13, tp=49.78 + 1599.80, ocfl=14150.13, ocl=2891.39, provc=89.51, ctl=260.61),
      dict(nca=191175.96, ca=33793.14, assets=224969.10, eq=46860.39, ncl=159044.36, cl=19064.35, exp=31137.93)),
]
NOTE = ("Built by hand from Nirlon's annual reports (in ₹ lakh, shown here in crore), as its results are filed with BSE, not with the NSE. It has no subsidiary. "
        "Its office park is investment property. Property management expenses are counted with other expenses; tenants' security deposits stay with other "
        "financial liabilities. FY26 tax is low, and profit high (₹346 crore), because moving to the new tax regime released ₹69.5 crore of deferred tax, once. "
        "FY23 depreciation (₹103 crore) is as the company charged it, about twice that of later years.")
