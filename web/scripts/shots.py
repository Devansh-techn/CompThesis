"""Retake the picture of the app shown on the landing page, and the one that appears when the site's link is shared. Run after any change to the design or the colours.
It prints where the numbered notes sit (per cent of the picture); copy them into NOTES in LandingPage.tsx.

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

W, H = 1280, 800

with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": W, "height": H}, device_scale_factor=2, reduced_motion="reduce")
    page.add_init_script("sessionStorage.setItem('ct-open', '1')")
    page.goto(f"{URL}/#/company/asian_paints/forecast")
    page.wait_for_selector("main .sec")
    page.wait_for_timeout(900)
    c = page.get_by_label(EDIT[0])
    c.fill(EDIT[1])
    c.press("Enter")
    page.wait_for_timeout(900)
    page.evaluate("document.activeElement.blur(); scrollTo(0, document.querySelector('.tabs').offsetTop)")
    page.wait_for_timeout(300)
    im = Image.open(io.BytesIO(page.screenshot())).convert("RGB").resize((1600, 1000), Image.LANCZOS)
    path = os.path.join(OUT, "forecast.webp")
    im.save(path, quality=84, method=6)
    print("forecast", os.path.getsize(path) // 1024, "KB")
    for name, loc in (("changed figure", page.get_by_label(EDIT[0])), ("tabs", page.locator(".tabs")), ("bar", page.locator(".tabs").locator("xpath=following-sibling::*[1]"))):
        b = loc.first.bounding_box()
        if b:
            print(name, "x %.1f-%.1f  y %.1f-%.1f" % (b["x"] / W * 100, (b["x"] + b["width"]) / W * 100, b["y"] / H * 100, (b["y"] + b["height"]) / H * 100))

    # the link preview: the first screen with our value filled in and no marker on it
    page = p.chromium.launch().new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1, reduced_motion="reduce")
    page.add_init_script("sessionStorage.setItem('ct-guess', '1700')")
    page.goto(f"{URL}/")
    page.wait_for_selector(".leaf")
    page.add_style_tag(content=".marker, .masthead nav, .under { display: none !important; }")
    page.wait_for_timeout(1500)
    path = os.path.join(os.path.dirname(OUT), "share.png")
    Image.open(io.BytesIO(page.screenshot())).convert("RGB").save(path, optimize=True)
    print("share", os.path.getsize(path) // 1024, "KB")
