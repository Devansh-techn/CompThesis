from common import year
U = {"2025": "https://media.ffycdn.net/eu/altana/87P54u9UbhAAwYWMooFx.pdf", "2023": "https://media.ffycdn.net/eu/altana/ygAx5wTSczgyn1KWi9F3.pdf",
     "2021": "https://media.ffycdn.net/eu/altana/JMk6vuQsimYmqe9BUCCh.pdf"}
S = 0.01   # the reports are in ₹ lakh
D = lambda **k: k
YEARS = [
 year("2021-12-31", U["2021"], "Annual report 2021, financial statements", S,
      D(rev=52213.10, oi=1633.28, mat=35839.76, pur=136.62, chg=-911.03, emp=3107.19, fin=24.93, dep=1211.30, oth=6214.13, exc=914.28, pbt=9137.76, tax=2449.59, pat=6688.17,
        cfo=2851.27, capex=1109.98, cfi=-3272.48, intp=24.93, div=396.38, cff=-421.31, dcash=-842.52),
      D(ppe=5491.61 + 7.06, cwip=1948.17, iprop=493.21, good=105.76, intang=3678.46, oncfa=417.40 + 3643.20, ctax=208.71, onca=110.83,
        inv=8392.84, curinv=26134.54, tr=8683.82, cash=349.22, bank=1414.73, ocfa=65.36 + 66.66, oca=48.18 + 590.10,
        esc=792.77, oe=49674.51, oncl=46.34, provnc=460.62, dtl=1236.20, tp=398.49 + 7210.70, ocfl=1463.75, provc=185.33 + 65.27, ctl=45.52, ocl=270.36),
      dict(nca=16104.41, ca=45745.45, assets=61849.86, eq=50467.28, ncl=1743.16, cl=9639.42, exp=45622.90)),
 year("2022-12-31", U["2023"], "Annual report 2023, financial statements (the year before, as shown there)", S,
      D(rev=64470.13, oi=2123.63, mat=42672.70, pur=209.08, chg=152.56, emp=3816.82, fin=61.76, dep=1239.10, oth=6600.64, exc=1072.04, pbt=12913.14, tax=3135.02, pat=9778.12,
        cfo=8295.35, capex=742.62, cfi=-7600.28, intp=61.76, div=396.38, cff=-458.14, dcash=236.93),
      D(ppe=6197.18 + 4.70, cwip=1249.69, iprop=484.85, good=105.76, intang=3043.02, iaud=19.78, oncfa=1741.98, ctax=51.90, onca=151.44,
        inv=7985.04, curinv=35628.58, tr=10238.63, cash=586.15, bank=3641.01, ocfa=0.16 + 119.53, oca=48.18 + 451.44,
        esc=792.77, oe=59067.25, oncl=46.34, provnc=63.87, dtl=1462.11, tp=268.45 + 7086.11, ocfl=1808.85, provc=100 + 460.33, ocl=592.94),
      dict(nca=13050.30, ca=58698.72, assets=71749.02, eq=59860.02, ncl=1572.32, cl=10316.68, exp=54752.66)),
 year("2023-12-31", U["2023"], "Annual report 2023, financial statements", S,
      D(rev=67989.00, oi=5295.34, mat=41349.71, pur=318.24, chg=463.83, emp=4049.67, fin=57.11, dep=1189.97, oth=7493.57, pbt=18362.24, tax=4632.71, pat=13729.53,
        cfo=13341.82, capex=1236.28, cfi=-13153.18, intp=55.64, div=396.38, cff=-452.02, dcash=-263.38),
      D(ppe=6789.05 + 4.56, cwip=986.88, iprop=476.49, good=105.76, intang=2565.07, iaud=718.25, oncfa=175.20, ctax=128.18, onca=206.33,
        inv=7323.90, curinv=51713.54, tr=10203.49, cash=322.77, bank=5380.56, ocfa=325.44, oca=627.10,
        esc=792.77, oe=72406.64, oncl=46.34, provnc=69.98, dtl=2340.11, tp=494.28 + 8271.25, ocfl=2464.91, provc=100 + 475.21, ocl=591.08),
      dict(nca=12155.77, ca=75896.80, assets=88052.57, eq=73199.41, ncl=2456.43, cl=12396.73, exp=54922.10)),
 year("2024-12-31", U["2025"], "Annual report 2025, financial statements (the year before, as shown there)", S,
      D(rev=74851.31, oi=5477.08, mat=46523.02, pur=1550.69, chg=-864.52, emp=4678.28, fin=65.85, dep=1503.07, oth=8526.97, pbt=18345.03, tax=4388.59, pat=13956.44,
        cfo=6322.30, capex=14514.10, cfi=7776.92, intp=63.50, div=396.38, cff=-459.88, dcash=13639.34),
      D(ppe=14577.98 + 4.42, cwip=978.03, iprop=468.13, good=105.76, intang=7170.52, iaud=891.81, oncfa=177.43, onca=74.64,
        inv=9505.39, curinv=37854.90, tr=12652.97, cash=13962.11, bank=1376.61, ocfa=316.45, oca=1416.99,
        esc=792.77, oe=85919.17, oncl=46.34, provnc=126.46, dtl=2342.48, tp=465.03 + 8776.64, ocfl=1845.48, provc=100 + 557.81, ctl=252.61, ocl=309.35),
      dict(nca=24448.72, ca=77085.42, assets=101534.14, eq=86711.94, ncl=2515.28, cl=12306.92, exp=61983.36)),
 year("2025-12-31", U["2025"], "Annual report 2025, financial statements", S,
      D(rev=84780.93, oi=4813.30, mat=50364.54, pur=2240.31, chg=-146.63, emp=5605.08, fin=51.34, dep=2126.76, oth=9499.17, pbt=19853.66, tax=5075.68, pat=14777.98,
        cfo=12711.05, capex=3087.84, cfi=-19434.89, intp=46.66, div=594.58, cff=-641.24, dcash=-7365.08),
      D(ppe=16161.20 + 4.28, cwip=821.64, iprop=459.77, good=105.76, intang=7241.82, iaud=1.75, oncfa=200.90, onca=373.59,
        inv=9704.87, curinv=59226.29, tr=14016.73, cash=6597.03, bank=313.99, ocfa=374.17, oca=1033.20,
        esc=792.77, oe=100027.81, oncl=46.50, provnc=310.87, dtl=3234.30, tp=68.93 + 8266.61, ocfl=1886.56, provc=100 + 694.01, ctl=398.07, ocl=810.56),
      dict(nca=25370.71, ca=91266.28, assets=116636.99, eq=100820.58, ncl=3591.67, cl=12224.74, exp=69740.57)),
]
NOTE = ("Built by hand from ELANTAS Beck India's annual reports (standalone, years to December, in ₹ lakh, shown here in crore), as its results are filed with BSE, not with the NSE. "
        "Right-of-use assets sit with plant; loans given sit with other financial assets.")
