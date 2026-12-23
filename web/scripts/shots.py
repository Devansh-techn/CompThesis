"""Retake the pictures of the app shown on the landing page. Run after any change to the design or the colours.

    uvicorn api.app:app --port 8000      (a copy without accounts)
    python web/scripts/shots.py [http://127.0.0.1:8000]
"""
import io
import os
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "shots")
EDIT = ("Decorative & home décor (India): volume, FY27", "12")

with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=2, reduced_motion="reduce")
    page.add_init_script("sessionStorage.setItem('ct-open', '1')")
    for tab in ("filings", "forecast", "valuation", "cases"):
        page.goto("about:blank")
        page.goto(f"{URL}/#/company/asian_paints/{tab}")
        page.wait_for_selector("main .sec")
        page.wait_for_timeout(900)
        if tab == "forecast":
            c = page.get_by_label(EDIT[0])
            c.fill(EDIT[1])
            c.press("Enter")
            page.wait_for_timeout(900)
        page.evaluate("document.activeElement.blur(); scrollTo(0, document.querySelector('.tabs').offsetTop - (%s))" % (0 if tab != "cases" else 0))
        page.wait_for_timeout(300)
        im = Image.open(io.BytesIO(page.screenshot())).convert("RGB").resize((1600, 1000), Image.LANCZOS)
        im.save(os.path.join(OUT, f"{tab}.webp"), quality=82, method=6)
        print(tab, os.path.getsize(os.path.join(OUT, f"{tab}.webp")) // 1024, "KB")
