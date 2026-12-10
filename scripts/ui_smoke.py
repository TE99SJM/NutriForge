"""Browser smoke test: loads key pages at phone, tablet and desktop sizes and checks for
horizontal overflow, console errors and core content. Requires: pip install playwright.

Usage: python scripts/ui_smoke.py http://localhost:8090 [screenshot_dir]
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8090"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else None
VIEWPORTS = {"iphone": (390, 844), "android": (412, 915), "tablet": (820, 1180), "desktop": (1440, 900)}


def main() -> int:
    failures = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, (w, h) in VIEWPORTS.items():
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 900 else 1,
                                is_mobile=w < 900, has_touch=w < 900)
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"{BASE}/?q=egg%20raw", wait_until="networkidle")
            page.wait_for_selector(".food-card")
            first = page.locator(".food-name").first.inner_text()
            if not first.startswith("Egg"):
                failures.append(f"{name}: first result {first!r}")
            over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            if over > 1:
                failures.append(f"{name} library: horizontal overflow {over}px")
            if OUT:
                OUT.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(OUT / f"{name}-library.png"))
            checks = []
            page.locator(".food-name").first.click()
            page.wait_for_selector(".ntable")
            checks.append(("food", None))
            if "not measured" not in page.content():
                failures.append(f"{name}: food page does not show 'not measured'")
            for path in ["/compare", "/custom/new", "/data", "/reference", "/generate"]:
                checks.append((path.strip("/").replace("/", "_"), path))
            for label, path in checks:
                if path:
                    page.goto(BASE + path, wait_until="networkidle")
                over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                if over > 1:
                    failures.append(f"{name} {label}: horizontal overflow {over}px")
                if OUT:
                    OUT.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=str(OUT / f"{name}-{label}.png"), full_page=False)
            if errors:
                failures.append(f"{name}: console errors {errors[:3]}")
            ctx.close()
        b.close()
    for f in failures:
        print("FAIL", f)
    print("ui smoke:", "FAILED" if failures else "passed", f"({len(VIEWPORTS)} viewports)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
