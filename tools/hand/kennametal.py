from common import year
U = {"26": "https://www.bseindia.com/xml-data/corpfiling/AttachHis/94de5c0d-dec2-45bc-8f08-91ddb7097fd5.pdf",
     "25": "https://images.kennametal.com/is/content/Kennametal/annual-report-fy-2024-25pdf",
     "24": "https://bseindia.com/xml-data/corpfiling/AttachHis/3ffdc8d3-972d-4220-9958-d5f4f48a07a5.pdf"}
S = 0.1   # the reports are in ₹ million
D = lambda **k: k
# Years end in June. Right-of-use assets sit with plant. The ₹20.8 crore of current tax assets at June 2024, shown under current assets,
# sit with other current assets. Interest on its income tax refund in FY24 is its exceptional item, as the company shows it.
YEARS = [
 year("2023-06-30", U["24"], "Annual report FY24, financial statements (the year before, as shown there)", S,
      D(rev=10771, oi=52, mat=2915, pur=2886, chg=200, emp=1485, fin=2, dep=389, oth=1770, pbt=1176, tax=299, pat=877,
        cfo=1158, capex=478, cfi=-453, lease=5, intp=2, div=440, cff=-447, dcash=258),
      D(ppe=2718 + 25, cwip=341, intang=3, oncfa=25, dta=24, ctax=420, onca=107, inv=2444, tr=1420, cash=892, bank=3, ocfa=41, oca=47,
        esc=220, oe=6663, nclease=18, provnc=78, clease=9, tp=41 + 708, ocfl=239, ocl=326, provc=208),
      dict(nca=3663, ca=4847, assets=8510, eq=6883, ncl=96, cl=1531, exp=9647)),
 year("2024-06-30", U["25"], "Annual report FY25, financial statements (the year before, as shown there)", S,
      D(rev=10999, oi=115, mat=2939, pur=3081, chg=-143, emp=1515, fin=6, dep=436, oth=1894, exc=127, pbt=1513, tax=408, pat=1105,
        cfo=1143, capex=294, cfi=-234, lease=8, intp=2 + 4, div=659, cff=-673, dcash=236),
      D(ppe=2912 + 27, cwip=79, intang=1, oncfa=24, dta=5, ctax=126, onca=20, inv=2709, tr=1781, cash=1128, bank=3, ocfa=47, oca=208 + 204,
        esc=220, oe=7115, nclease=21, provnc=9, clease=9, tp=56 + 1033, ocfl=265, ocl=356, provc=190),
      dict(nca=3194, ca=6080, assets=9274, eq=7335, ncl=30, cl=1909, exp=9728)),
 year("2025-06-30", U["26"], "Annual report FY26, financial statements (the year before, as shown there)", S,
      D(rev=11703, oi=144, mat=3158, pur=3324, chg=-215, emp=1582, fin=4, dep=460, oth=2132, pbt=1402, tax=373, pat=1029,
        cfo=1448, capex=312, cfi=-39, lease=9, intp=2 + 2, div=879, cff=-892, dcash=517),
      D(ppe=2712 + 21, cwip=80, oncfa=21, dta=41, ctax=79, onca=61, inv=2949, tr=1905, cash=1645, bank=9, ocfa=57, oca=87,
        esc=220, oe=7253, nclease=15, provnc=10, clease=10, tp=69 + 1054, ocfl=385, ocl=478, provc=173),
      dict(nca=3015, ca=6652, assets=9667, eq=7473, ncl=25, cl=2169, exp=10445)),
 year("2026-06-30", U["26"], "Annual report FY26, financial statements", S,
      D(rev=15107, oi=108, mat=5470, pur=4710, chg=-2250, emp=1872, fin=3, dep=479, oth=2268, pbt=2663, tax=703, pat=1960,
        cfo=183, capex=536, cfi=-480, lease=8, intp=1, div=879, cff=-888, dcash=-1185),
      D(ppe=2809 + 14, cwip=66, oncfa=21, dta=78, ctax=7, onca=24, inv=6088, tr=2694, cash=460, bank=12, ocfa=54, oca=322,
        esc=220, oe=8317, nclease=11, provnc=9, clease=8, tp=187 + 2562, ocfl=408, ocl=580, provc=242, ctl=105),
      dict(nca=3019, ca=9630, assets=12649, eq=8537, ncl=20, cl=4092, exp=12552)),
]
NOTE = ("Built by hand from Kennametal India's annual reports (standalone, years to June, in ₹ million, shown here in crore), as its results are filed with BSE, not with the NSE. "
        "It has no subsidiary. Right-of-use assets sit with plant. The ₹20.8 crore of current tax assets at June 2024 sit with other current assets. "
        "The FY24 exceptional item is interest on an income tax refund. FY26 cash from operations is low because inventories doubled, to ₹609 crore.")
