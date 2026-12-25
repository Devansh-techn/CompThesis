from common import year
U = {"26": "https://kmchhospitals.com/wp-content/uploads/2026/05/Board-Outcome-22.05.2026.pdf",
     "25": "https://kmchhospitals.com/wp-content/uploads/2026/04/Corrigendum-to-Annual-Report-2024-25_.pdf",
     "24": "https://bseindia.com/xml-data/corpfiling/AttachHis/ba8d45c6-6078-4639-80ce-98b47a200ed4.pdf"}
S = 0.01   # the reports are in ₹ lakh
D = lambda **k: k
# The company has no subsidiary, so its own accounts are the whole of it. Consulting charges paid to doctors, a line of their own in its
# accounts, are counted with other expenses. Right-of-use assets sit with plant. Its cash flow statement measures cash and bank balances
# together, so the change in cash is the change in both; the long bank deposits stay on the bank balances line, where the company puts them.
YEARS = [
 year("2023-03-31", U["24"], "Annual report 2023-24, financial statements (the year before, as shown there)", S,
      D(rev=101974.68, oi=1598.77, mat=28284.31, emp=17969.70, fin=4015.61, dep=8912.50, oth=15160.43 + 13708.91, pbt=15521.99, tax=3918.00 - 106.98 + 134.36, pat=11576.61,
        cfo=26291.22, capex=12739.58, cfi=-12685.85, lease=429.84, intp=3652.65, div=657.90, cff=-8570.29, dcash=5035.08),
      D(ppe=105413.34 + 3181.19, cwip=2332.38, intang=160.10, ncinv=26.40, oncfa=2752.24, onca=441.21,
        inv=1372.40, tr=2135.12, cash=1795.19, bank=23063.82, ocfa=569.71, oca=569.21,
        esc=1094.23, oe=70810.20, ncborr=44736.75, nclease=3571.26, oncl=42.69 + 9.85, provnc=1880.59, dtl=3550.53,
        cborr=2562.32, clease=220.94, tp=78.95 + 2654.45, ocfl=5887.89, ocl=6126.33, provc=582.02, ctl=3.31),
      dict(nca=114306.86, ca=29505.45, assets=143812.31, eq=71904.43, ncl=53791.67, cl=18116.21, exp=88051.46)),
 year("2024-03-31", U["25"], "Annual report 2024-25 (corrected version), financial statements (the year before, as shown there)", S,
      D(rev=121955.27, oi=2094.92, mat=32389.87, emp=21946.54, fin=3294.39, dep=9213.62, oth=17574.88 + 15875.22, pbt=23755.67, tax=5633.10 - 65.65 + 215.15, pat=17973.07,
        cfo=34413.26, capex=13842.26, cfi=-13817.23, lease=539.64, intp=2860.16, div=1090.39, cff=-24349.17, dcash=-3753.14),
      D(ppe=108790.74 + 2829.11, cwip=3863.10, intang=148.34, ncinv=45.35, oncfa=1498.53, onca=1606.81,
        inv=1469.85, tr=1680.54, cash=5960.21, bank=15145.66, ocfa=337.74, oca=447.42,
        esc=1094.23, oe=87759.62, ncborr=25318.08, nclease=3334.74, oncl=187.00 + 6.50, provnc=2020.95, dtl=3789.41,
        cborr=2122.01, clease=260.77, tp=188.06 + 2451.37, ocfl=8684.05, ocl=5995.67, provc=610.94),
      dict(nca=118781.98, ca=25041.42, assets=143823.40, eq=88853.85, ncl=34656.68, cl=20312.87, exp=100294.52)),
 year("2025-03-31", U["26"], "Audited results for the year to 31 March 2026, filed with BSE (the year before, as shown there)", S,
      D(rev=136973.73 + 137.57, oi=2210.42, mat=39601.11, emp=25118.15, fin=3267.67, dep=9758.66, oth=19136.55 + 14684.22, pbt=27755.36, tax=6729.90 + 27.80 + 103.04, pat=20894.62,
        cfo=33460.79, capex=35309.94, cfi=-33383.21, lease=538.78, intp=2927.36, div=1074.28, cff=6209.37, dcash=6286.95),
      D(ppe=125485.41 + 2463.66, cwip=14957.20, intang=320.54, iaud=442.88, ncinv=34.30, oncfa=1769.31, onca=1474.07,
        inv=1561.58, tr=3083.62, cash=1429.90, bank=25962.92, ocfa=393.64, oca=612.41,
        esc=1094.23, oe=107522.00, ncborr=34832.90, nclease=3054.14, oncl=255.68 + 8.86, provnc=2363.50, dtl=3874.44,
        cborr=3356.98, clease=289.74, tp=414.64 + 2534.18, ocfl=12550.88, ocl=6717.49, provc=740.75, ctl=381.03),
      dict(nca=146947.37, ca=33044.07, assets=179991.44, eq=108616.23, ncl=44389.52, cl=26985.69, exp=111566.36)),
 year("2026-03-31", U["26"], "Audited results for the year to 31 March 2026, filed with BSE", S,
      D(rev=158415.16 + 148.52, oi=2824.73, mat=44807.90, emp=30648.45, fin=3201.69, dep=10939.40, oth=22111.11 + 17110.72, pbt=32569.14, tax=7962.54 - 44.76 + 205.36, pat=24446.00,
        cfo=36183.43, capex=25195.45, cfi=-23018.48, lease=605.99, intp=2877.89, div=1091.36, cff=-5836.97, dcash=7327.98),
      D(ppe=144110.75 + 2413.36, cwip=13496.02, intang=828.24, iaud=17.46, ncinv=51.87, oncfa=1856.26, onca=1740.36,
        inv=2025.09, tr=3808.02, cash=6372.38, bank=28348.42, ocfa=562.52, oca=977.36,
        esc=1094.23, oe=130832.29, ncborr=31735.41, nclease=2986.82, oncl=112.51 + 6.91, provnc=3101.45, dtl=4064.41,
        cborr=5192.73, clease=359.76, tp=373.92 + 2072.04, ocfl=17726.54, ocl=6224.14, provc=724.95),
      dict(nca=164514.32, ca=42093.79, assets=206608.11, eq=131926.52, ncl=42007.51, cl=32674.08, exp=128819.27)),
]
NOTE = ("Built by hand from Kovai Medical Center and Hospital's annual reports and audited results, as its results are filed with BSE, not with the NSE. "
        "It has no subsidiary, so these are its own accounts. Consulting charges paid to doctors (₹221 crore in FY26) are counted with other expenses. "
        "Right-of-use assets sit with plant. Its cash flow statement counts bank deposits with cash, so the change in cash shown is the change in both. "
        "FY26 and the year before it are from the audited results filed with BSE, which regroup FY25 slightly against its annual report; a later correction "
        "to those results changed only the tax split of the March 2026 quarter, not the year.")
