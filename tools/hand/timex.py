from common import year
U = {"26": "https://www.timexindia.com/pdf/TIMEX_Annual_Report_2026.pdf",
     "25": "https://www.timexindia.com/wp-content/uploads/2025/07/TIMEX-AR-2025_Final.pdf",
     "24": "https://bseindia.com/xml-data/corpfiling/AttachHis/51f1b405-869e-462f-99dc-74f188034bd2.pdf"}
S = 0.01   # the reports are in ₹ lakh
D = lambda **k: k
# Right-of-use assets sit with plant. Lease payments are shown with their interest in one line. The cumulative redeemable preference
# shares held by the parent are on the long-term borrowings line, where the company itself puts them.
YEARS = [
 year("2023-03-31", U["24"], "Audited results for the year to 31 March 2024, filed with BSE (the year before, as shown there)", S,
      D(rev=38345, oi=33, mat=15254, pur=9942, chg=-3441, emp=4639, fin=532, dep=360, oth=8125, pbt=2967, tax=-1685, pat=4652,
        cfo=983, capex=145, cfi=-134, lease=255, intp=421, cff=-755, dcash=94),
      D(ppe=586 + 1054, cwip=16, intang=16, oncfa=88, dta=1684, ctax=45, onca=25, inv=9588, tr=5237, cash=128, bank=2, ocfa=10, oca=953,
        esc=1010, oe=5042, ncborr=167, nclease=960, provnc=1428, cborr=2297, clease=174, tp=508 + 6094, ocfl=690, ocl=515, provc=547),
      dict(nca=3514, ca=15918, assets=19432, eq=6052, ncl=2555, cl=10825, exp=35411)),
 year("2024-03-31", U["25"], "Annual report 2024-25, financial statements (the year before, as shown there); balance sheet from the audited results for 2023-24", S,
      D(rev=41891, oi=277, mat=15128, pur=10760, chg=-1522, emp=4324, fin=383, dep=358, oth=9961, pbt=2776, tax=692, pat=2084,
        cfo=3248, capex=151, cfi=-142, lease=278, intp=268, cff=-2843, dcash=263),
      D(ppe=573 + 878, intang=38, oncfa=81, dta=994, ctax=81, onca=31, inv=10625, tr=5114, cash=391, bank=2, ocfa=25, oca=1285,
        esc=1010, oe=7119, ncborr=182, nclease=788, provnc=1587, clease=195, tp=726 + 6468, ocfl=837, ocl=382, provc=824),
      dict(nca=2676, ca=17442, assets=20118, eq=8129, ncl=2557, cl=9432, exp=39392)),
 year("2025-03-31", U["26"], "Annual report 2025-26, financial statements (the year before, as shown there)", S,
      D(rev=53810, oi=172, mat=18009, pur=15697, chg=-2717, emp=5476, fin=361, dep=330, oth=12549, pbt=4277, tax=1135, pat=3142,
        cfo=-315, capex=90, cfi=-37, lease=277, intp=76, cff=-39, dcash=-391),
      D(ppe=513 + 684, cwip=6, intang=19, oncfa=90, dta=816, ctax=107, onca=38, inv=15131, tr=5467, bank=2, ocfa=24, oca=2310,
        esc=1010, oe=7390, ncborr=2930, nclease=565, oncl=127, provnc=1225, cborr=456, clease=223, tp=1061 + 6252, ocfl=2014, ocl=883, provc=868, ctl=203),
      dict(nca=2273, ca=22934, assets=25207, eq=8400, ncl=4847, cl=11960, exp=49705)),
 year("2026-03-31", U["26"], "Annual report 2025-26, financial statements", S,
      D(rev=79859, oi=204, mat=29469, pur=19006, chg=-3120, emp=6124, fin=549, dep=340, oth=16970, exc=-531, pbt=10194, tax=2650, pat=7544,
        cfo=9099, capex=190, cfi=-59, lease=301, intp=65, div=2365, cff=-5645, dcash=3395),
      D(ppe=592 + 539, cwip=8, intang=3, iaud=9, oncfa=106, dta=1002, ctax=107, onca=26, inv=19693, tr=5816, cash=3395, bank=2, ocfa=21, oca=2458,
        esc=1010, oe=10118, ncborr=2949, nclease=268, oncl=421, provnc=1718, clease=335, tp=2347 + 9732, ocfl=2424, ocl=998, provc=1174, ctl=283),
      dict(nca=2392, ca=31385, assets=33777, eq=11128, ncl=5356, cl=17293, exp=69338)),
]
NOTE = ("Built by hand from Timex Group India's annual reports and audited results, as its results are filed with BSE, not with the NSE. Right-of-use assets sit with plant. "
        "The cumulative redeemable preference shares held by its parent are counted as long-term borrowings, where the company puts them; the ₹23.65 crore paid on them "
        "in FY26 is shown as a dividend. The FY26 exceptional item is the one-time cost of the new labour codes.")
