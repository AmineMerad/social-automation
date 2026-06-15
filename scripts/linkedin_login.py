"""LinkedIn login helper — run once to save session cookies."""
from __future__ import annotations

import json
from playwright.sync_api import sync_playwright
from core.config import settings
from platforms.linkedin import LinkedInPublisher


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
        page.fill('input[name="session_key"]', settings.linkedin_email)
        page.fill('input[name="session_password"]', settings.linkedin_password)
        page.click('button[type="submit"]')
        print("Solve any 2FA / captcha, then press Enter.")
        input(">>> ")
        if "checkpoint" in page.url or "login" in page.url:
            print(f"Still on {page.url} — finish, then press Enter.")
            input(">>> ")
        cookies = ctx.cookies()
        LinkedInPublisher.SESSION_FILE.write_text(json.dumps(cookies))
        print(f"✓ Saved {len(cookies)} cookies to {LinkedInPublisher.SESSION_FILE}")
        browser.close()


if __name__ == "__main__":
    main()
