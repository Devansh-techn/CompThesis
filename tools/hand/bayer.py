from common import year
U = {"26": "https://bag-p-001.sitecorecontenthub.cloud/api/public/content/bayer-cropscience-ltd-ar-2025-26-ctc-pdf-200726-india-8f41c14b34e84b2aa145b513c7a090fb?v=10d4e63c",
     "24": "https://bag-p-001.sitecorecontenthub.cloud/api/public/content/bb51f6e08a144d2a8729b082b8dc49ac?v=f67f8f00",
     "22": "https://bag-p-001.sitecorecontenthub.cloud/api/public/content/068e48f8c1a64d2a9cf8f3e7863b47db?v=922c647f"}
S = 0.1   # the reports are in ₹ million
D = lambda **k: k
YEARS = [
 year("2022-03-31", U["22"], "Annual report 2021-22, financial statements", S,
      D(rev=47344, oi=546, mat=25779, pur=2304, chg=-1441, emp=4631, fin=129, dep=645, oth=7960, exc=585, pbt=8468, tax=2015, pat=6453, cfo=2155, capex=554, cfi=642, lease=263, intp=42, div=6728, cff=-7033, dcash=-4236),
      D(ppe=4371, cwip=133, iprop=261, intang=43, iaud=850, oncfa=68, ctax=1716, dta=73, onca=259, inv=15120, curinv=385, tr=10047, cash=7809, bank=65, ocfa=102, oca=2227,
        esc=449, oe=24794, nclease=518, provnc=1175, clease=346, tp=154 + 8044, ocfl=444, ocl=6348, provc=1098, ctl=159),
      dict(nca=7774, ca=35755, assets=43529, eq=25243, ncl=1693, cl=16593, exp=40007)),
 year("2023-03-31", U["24"], "Annual report 2023-24, financial statements (the year before, as shown there)", S,
      D(rev=51397, oi=639, mat=25418, pur=2773, chg=-31, emp=5343, fin=223, dep=795, oth=8652, exc=1038, pbt=9901, tax=2319, pat=7582, cfo=6093, capex=773, cfi=833, lease=409, intp=112, div=5611, cff=-6132, dcash=794),
      D(ppe=4284, cwip=29, iprop=256, intang=84, iaud=1063, oncfa=54, ctax=1768, onca=284, inv=18072, curinv=411, tr=9756, cash=8608, bank=72, ocfa=98, oca=1947,
        esc=449, oe=26672, nclease=364, provnc=1523, dtl=3, clease=371, tp=117 + 8615, ocfl=444, ocl=7069, provc=1130, ctl=29),
      dict(nca=7822, ca=38964, assets=46786, eq=27121, ncl=1890, cl=17775, exp=43173)),
 year("2024-03-31", U["24"], "Annual report 2023-24, financial statements", S,
      D(rev=51032, oi=810, mat=27184, pur=1393, chg=539, emp=4354, fin=196, dep=740, oth=7867 + 155, pbt=9414, tax=2009, pat=7405, cfo=9516, capex=457, cfi=4, lease=418, intp=78, div=6067, cff=-6563, dcash=2957),
      D(ppe=3762, cwip=64, iprop=251, intang=132, iaud=1122, oncfa=72, ctax=1200, onca=313, inv=15452, curinv=539, tr=9601, cash=11568, bank=72, ocfa=80, oca=1743,
        esc=449, oe=28045, nclease=210, provnc=1253, dtl=40, clease=261, tp=145 + 5906, ocfl=486, ocl=8639, provc=518, ctl=19),
      dict(nca=6916, ca=39055, assets=45971, eq=28494, ncl=1503, cl=15974, exp=42428)),
 year("2025-03-31", U["26"], "Annual report 2025-26, financial statements (the year before, as shown there)", S,
      D(rev=54734, oi=1197, mat=35864, pur=1530, chg=-3406, emp=4498, fin=170, dep=849, oth=9352, pbt=7074, tax=1394, pat=5680, cfo=2620, capex=258 + 151, cfi=856, lease=491, intp=85, div=5608, cff=-6194, dcash=-2718),
      D(ppe=4269, cwip=5, iprop=246, intang=182, iaud=1182, oncfa=48, ctax=1293, dta=97, onca=421, inv=23618, curinv=354, tr=9521, cash=8855, bank=82, ocfa=77, oca=2209,
        esc=449, oe=28055, nclease=616, provnc=1102, clease=435, tp=223 + 10761, ocfl=623, ocl=9307, provc=871, ctl=17),
      dict(nca=7743, ca=44716, assets=52459, eq=28504, ncl=1718, cl=22237, exp=48857)),
 year("2026-03-31", U["26"], "Annual report 2025-26, financial statements", S,
      D(rev=56750, oi=950, mat=31525, pur=2200, chg=50, emp=4381, fin=198, dep=940, oth=9857, pbt=8549, tax=1657, pat=6892, cfo=10785, capex=399 + 246, cfi=725, lease=492, intp=128, div=5628, cff=-6238, dcash=5272),
      D(ppe=4015, cwip=49, iprop=241, intang=328, iaud=1225, oncfa=44, ctax=1313, dta=124, onca=472, inv=21355, curinv=574, tr=11155, cash=14146, bank=72, ocfa=122, oca=1759,
        esc=449, oe=29208, nclease=388, provnc=1274, clease=430, tp=279 + 12100, ocfl=1332, ocl=10470, provc=1019, ctl=45),
      dict(nca=7811, ca=49183, assets=56994, eq=29657, ncl=1662, cl=25675, exp=49151)),
]
NOTE = ("Built by hand from Bayer CropScience's annual reports (standalone, in ₹ million, shown here in crore), as its results are filed with BSE, not with the NSE. "
        "The impairment of ₹15.5 crore in FY24 is counted with other expenses, where the company shows it.")
