"""Helper: log into Instagram once, save the session cookies so the
publisher can re-use them without re-entering credentials.

Run this on a workstation with a display (not headless on a server) the
first time. After that, the cookies are valid for weeks.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright
from core.config import settings
from platforms.instagram import InstagramPublisher


def main():
    with sync_playwright() as pw:
        # Use headless=False so you can solve captchas / 2FA manually
        browser = pw.chromium.launch(headless=False)
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        page.goto("https://www.instagram.com/accounts/login/", wait_until="domcontentloaded")
        time.sleep(2)
        page.fill('input[name="username"]', settings.instagram_username)
        page.fill('input[name="password"]', settings.instagram_password)
        page.click('button[type="submit"]')

        print("Solve any 2FA / captcha in the browser, then press Enter here.")
        input(">>> ")

        if "login" in page.url or "challenge" in page.url:
            print(f"Still on {page.url} — finish the challenge then press Enter.")
            input(">>> ")

        cookies = ctx.cookies()
        InstagramPublisher.SESSION_FILE.write_text(json.dumps(cookies))
        print(f"✓ Saved {len(cookies)} cookies to {InstagramPublisher.SESSION_FILE}")
        browser.close()


if __name__ == "__main__":
    main()
