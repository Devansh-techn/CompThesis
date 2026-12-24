"""Take the picture that appears when the site's link is shared: the front page's first screen, without what can be pressed.
Run after any change to it or to the colours, then build again.

    uvicorn api.app:app --port 8000
    python web/scripts/shots.py [http://127.0.0.1:8000]
"""
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "share.png")
SOFT = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]      # draws without a graphics card
PLAIN = """.l-pin nav, .l-copy .l-find, .l-copy .l-free, .l-foot { display: none !important }
.l-copy { bottom: 40px !important; width: 620px !important } .land h1 { font-size: 92px !important } .l-sub { font-size: 25px !important; max-width: 21em !important }"""

with sync_playwright() as p:
    page = p.chromium.launch(args=SOFT).new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=2, reduced_motion="reduce")
    page.goto(URL)
    page.wait_for_selector(".l-pin canvas")
    page.add_style_tag(content=PLAIN)
    page.evaluate("document.fonts.ready.then(() => dispatchEvent(new Event('resize')))")
    page.wait_for_timeout(15000)
    page.locator(".l-pin").screenshot(path=OUT, scale="css")
print("share.png", os.path.getsize(OUT) // 1024, "KB")
