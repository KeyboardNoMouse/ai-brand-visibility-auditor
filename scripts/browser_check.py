"""Browser smoke checks for the built, read-only demo. Optionally update README images."""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM") or None)
    for width in (1360, 390, 320):
        page = browser.new_page(viewport={"width": width, "height": 1010 if width > 700 else 844})
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(os.getenv("BASE_URL", "http://127.0.0.1:8000"))
        page.get_by_text("Readiness breakdown").wait_for(timeout=15000)
        page.evaluate("document.fonts.ready")

        def capture(name):
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                name,
                width,
            )
            if "--screenshots" in sys.argv and width != 320:
                page.screenshot(path=str(root / "docs" / f"{name}-{width}.png"), full_page=True)

        capture("overview")
        page.get_by_text("Crawler rules", exact=True).click()
        assert page.get_by_text("GPTBot", exact=True).is_visible()
        page.get_by_text("AI visibility", exact=True).click()
        assert page.get_by_text("Gemini recommendations", exact=True).is_visible()
        page.get_by_role("button", name="Benchmark", exact=True).click()
        assert page.locator(".compare").count() == 10
        capture("benchmark")
        page.get_by_role("combobox").select_option("words")
        assert "Razorpay" in page.locator(".compare").first.inner_text()
        page.locator(".compare").filter(has_text="Figma").click()
        page.get_by_text("Crawler rules", exact=True).click()
        assert page.get_by_text("Blocked", exact=True).count() == 3
        with page.expect_download() as info:
            page.get_by_text("Export JSON").click()
        assert info.value.suggested_filename.endswith(".json")
        page.get_by_role("button", name="New audit", exact=True).click()
        page.get_by_text("Read-only demo").wait_for()
        page.get_by_text("Explore benchmark").click()
        page.get_by_text("Audit history", exact=True).first.click()
        assert page.get_by_text("Private workspace").is_visible()
        page.get_by_role("button", name="Method", exact=True).click()
        assert page.get_by_text("How Signal works").is_visible()
        assert not errors, errors
        print("PASS", width)
        page.close()
    browser.close()
