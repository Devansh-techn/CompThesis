"""Take the picture that appears when the site's link is shared: the words on the front page, without the button.
Run after any change to them or to the colours, then build again.

    uvicorn api.app:app --port 8000
    python web/scripts/shots.py [http://127.0.0.1:8000]
"""
import os
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public", "share.png")

with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": 1200, "height": 630}, reduced_motion="reduce")
    page.goto(URL)
    page.wait_for_selector(".saying")
    page.evaluate("document.fonts.ready")
    page.add_style_tag(content=".words .cta { display: none }")
    page.wait_for_timeout(500)
    page.screenshot(path=OUT)
print("share.png", os.path.getsize(OUT) // 1024, "KB")
