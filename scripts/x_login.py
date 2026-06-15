"""Same idea as instagram_login.py but for X / Twitter.
Run once on a workstation with a display, then the cookies get reused."""
from __future__ import annotations

import json
from playwright.sync_api import sync_playwright
from core.config import settings
from platforms.x_twitter import XPublisher


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)
        ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        page = ctx.new_page()
        page.goto("https://x.com/login", wait_until="domcontentloaded")
        print("Log in (and solve any 2FA) in the browser, then press Enter here.")
        input(">>> ")
        if "login" in page.url:
            print(f"Still on {page.url} — finish and press Enter.")
            input(">>> ")
        cookies = ctx.cookies()
        XPublisher.SESSION_FILE.write_text(json.dumps(cookies))
        print(f"✓ Saved {len(cookies)} cookies to {XPublisher.SESSION_FILE}")
        browser.close()


if __name__ == "__main__":
    main()
