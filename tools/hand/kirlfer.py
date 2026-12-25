from common import year
U = {"26": "https://www.kirloskarferrous.com/documents/174991/o/Results%20website.pdf/c1f8c727-47e3-4140-2410-c034482415b6",
     "25": "https://www.kirloskarferrous.com/documents/174991/4aaee833-0a30-16ae-e727-374a709138cf",
     "24": "https://bseindia.com/xml-data/corpfiling/AttachHis/0c40c249-8793-4eeb-ba0c-86629c39a91d.pdf"}
S = 1   # the reports are in ₹ crore
D = lambda **k: k
# Consolidated. The non-controlling interest is a few lakh at most (₹0.11 crore at March 2023, -₹0.01 crore after), so it is left inside
# other equity, as the FY26 results themselves show it. Loans given sit with other financial assets; current tax assets with other current assets.
YEARS = [
 year("2023-03-31", U["24"], "Annual report 2023-24, consolidated financial statements (the year before, as shown there)", S,
      D(rev=6417.45, oi=49.33, mat=3717.86, chg=-19.89, emp=319.68, fin=95.47, dep=172.58, oth=1564.09, pbt=616.99, tax=169.54 - 6.98 + 17.10, pat=437.33,
        cfo=797.73, capex=481.27, cfi=-399.12, lease=2.33, intp=104.28 + 1.28, div=76.38, cff=-423.37, dcash=-24.75),
      D(ppe=3063.83, cwip=170.33, intang=3.19, iaud=35.16, ncinv=1.03, oncfa=0.23 + 35.88, onca=65.71,
        inv=1078.49, tr=817.81, cash=55.83, bank=6.84, ocfa=2.64 + 9.08, oca=21.58 + 113.87,
        esc=81.93, oe=2926.43 + 0.11, ncborr=369.79, nclease=5.69, provnc=11.16, dtl=206.72,
        cborr=594.09, clease=1.67, tp=32.44 + 999.30, ocfl=147.10, ocl=71.18, provc=11.27, ctl=22.62),
      dict(nca=3375.36, ca=2106.14, assets=5481.50, eq=3008.47, ncl=593.36, cl=1879.67, exp=5849.79)),
 year("2024-03-31", U["25"], "Annual report 2024-25, consolidated financial statements (the year before, as shown there)", S,
      D(rev=6146.29, oi=13.36, mat=3392.33, chg=-17.78, emp=337.06, fin=120.34, dep=239.38, oth=1572.10, exc=-63.32, pbt=452.90, tax=130.50 - 0.26 + 25.00, pat=297.66,
        cfo=562.05, capex=532.32, cfi=-520.58, lease=2.35, intp=120.68, div=90.50, cff=-61.59, dcash=-20.12),
      D(ppe=3216.15, cwip=457.73, intang=2.56, iaud=37.41, ncinv=1.13, oncfa=0.13 + 33.76, onca=58.97,
        inv=1026.82, tr=896.58, cash=35.71, bank=9.89, ocfa=2.24 + 2.84, oca=12.50 + 100.08,
        esc=82.11, oe=3149.13 - 0.01, ncborr=520.90, nclease=3.88, provnc=13.08, dtl=229.68,
        cborr=696.94, clease=1.79, tp=32.38 + 824.80, ocfl=246.97, ocl=70.23, provc=22.51, ctl=0.11),
      dict(nca=3807.84, ca=2086.66, assets=5894.50, eq=3231.23, ncl=767.54, cl=1895.73, exp=5643.43)),
 year("2025-03-31", U["26"], "Audited results for the year to 31 March 2026, consolidated (the year before, as shown there)", S,
      D(rev=6564.23, oi=52.58, mat=3780.15, chg=-48.94, emp=352.77, fin=144.44, dep=255.83, oth=1724.07, pbt=408.49, tax=97.24 + 18.65 - 1.44, pat=294.04,
        cfo=655.79, capex=484.55, cfi=-474.55, lease=1.77, intp=144.07, div=90.36, cff=-172.96, dcash=8.28),
      D(ppe=3486.68, cwip=336.80, intang=26.33, iaud=2.00, ncinv=0.94, oncfa=0.14 + 45.33, onca=79.14,
        inv=1126.71, tr=1044.05, cash=42.24, bank=26.70, ocfa=2.25 + 17.50, oca=9.26 + 102.65,
        esc=82.31, oe=3352.85, ncborr=417.12, nclease=1.58, provnc=12.32, dtl=244.72,
        cborr=858.74, clease=0.83, tp=57.61 + 1012.68, ocfl=189.34, ocl=82.64, provc=35.89, ctl=0.09),
      dict(nca=3977.36, ca=2371.36, assets=6348.72, eq=3435.16, ncl=675.74, cl=2237.82, exp=6208.32)),
 year("2026-03-31", U["26"], "Audited results for the year to 31 March 2026, consolidated", S,
      D(rev=6888.57, oi=62.36, mat=3864.17, pur=18.80, chg=13.15, emp=369.85, fin=125.37, dep=266.91, oth=1780.88, exc=-15.15, pbt=496.65, tax=110.81 + 26.65 + 1.38, pat=357.81,
        cfo=941.98, capex=448.26, cfi=-443.75, lease=0.81, intp=125.14, div=90.63, cff=-453.47, dcash=44.76),
      D(ppe=3584.70, cwip=312.25, intang=25.70, iaud=19.96, ncinv=0.94, oncfa=0.32 + 42.43, onca=122.09,
        inv=1073.28, tr=1089.95, cash=87.00, bank=34.85, ocfa=2.93 + 20.56, oca=0.10 + 142.01,
        esc=82.46, oe=3630.92, ncborr=236.76, nclease=1.35, provnc=21.67, dtl=273.30,
        cborr=797.54, clease=0.49, tp=59.09 + 1120.86, ocfl=113.78, ocl=86.83, provc=41.17, ctl=92.85),
      dict(nca=4108.39, ca=2450.68, assets=6559.07, eq=3713.38, ncl=533.08, cl=2312.61, exp=6439.13)),
]
NOTE = ("Built by hand from Kirloskar Ferrous Industries' annual reports and audited results (consolidated, in ₹ crore), as its results are filed with BSE, not with the NSE. "
        "ISMT, bought in 2022-23 and since merged in, is inside every year as the company restated it. The non-controlling interest is ₹0.11 crore or less and is left in "
        "other equity. The FY24 exceptional item (₹63 crore) is the write-down of the Tridem group's plant (₹41 crore) and the bankruptcy of its Swedish subsidiaries (₹21 crore); "
        "the FY26 one (₹15 crore) is the one-time cost of the new labour codes, less the gain on closing a Luxembourg subsidiary. "
        "FY25 and FY26 are from the audited results filed with BSE, which regroup FY25 slightly against its annual report.")
