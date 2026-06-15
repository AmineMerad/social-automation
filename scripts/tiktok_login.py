"""TikTok login helper — run once to save session cookies."""
from __future__ import annotations

import json
from playwright.sync_api import sync_playwright
from core.config import settings
from platforms.tiktok import TikTokPublisher


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"],
        )
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        page.goto("https://www.tiktok.com/login", wait_until="domcontentloaded")
        print("Log in (QR or phone + 2FA) in the browser, then press Enter.")
        input(">>> ")
        if "login" in page.url:
            print(f"Still on {page.url} — finish, then press Enter.")
            input(">>> ")
        cookies = ctx.cookies()
        TikTokPublisher.SESSION_FILE.write_text(json.dumps(cookies))
        print(f"✓ Saved {len(cookies)} cookies to {TikTokPublisher.SESSION_FILE}")
        browser.close()


if __name__ == "__main__":
    main()
