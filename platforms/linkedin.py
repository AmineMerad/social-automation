"""LinkedIn publisher via Playwright.

This is the easiest platform to automate reliably — the desktop UI changes
slowly. For B2B audiences, LinkedIn is also the highest-ROI network to be
active on, so we ship this first.

NOTE: LinkedIn's official API only allows posting for approved Marketing
Developer Platform partners. This script uses session-based browser
automation as a workaround. Don't blast at high frequency — 1 post/day max,
and mix with manual activity on the account to look human.
"""
from __future__ import annotations

import time
from pathlib import Path

from playwright.sync_api import sync_playwright, Page, Browser

from core.config import settings
from core.db import Post
from platforms.base import BasePublisher, Comment


class LinkedInPublisher(BasePublisher):
    name = "linkedin"
    SESSION_FILE = settings.data_dir / "linkedin_session.json"

    def __init__(self, headless: bool = True):
        super().__init__()
        self.headless = headless
        self._browser: Browser | None = None
        self._page: Page | None = None

    def _start(self) -> Page:
        if self._page:
            return self._page
        pw = sync_playwright().start()
        self._browser = pw.chromium.launch(headless=self.headless)
        ctx = self._browser.new_context(
            viewport={"width": 1440, "height": 900},
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        )
        if self.SESSION_FILE.exists():
            ctx.add_cookies(self._load_cookies())
        self._page = ctx.new_page()
        return self._page

    def _save_cookies(self) -> None:
        # Playwright stores cookies on the context, not the page
        # We persist them so we don't re-login every run
        if not self._browser:
            return
        ctx = self._browser.contexts[0]
        cookies = ctx.cookies()
        import json
        self.SESSION_FILE.write_text(json.dumps(cookies))

    def _load_cookies(self) -> list[dict]:
        import json
        return json.loads(self.SESSION_FILE.read_text())

    def login(self) -> None:
        page = self._start()
        page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
        if "feed" in page.url:
            self.log.info("Already logged in (cookie session valid)")
            return

        page.fill('input[name="session_key"]', settings.linkedin_email)
        page.fill('input[name="session_password"]', settings.linkedin_password)
        page.click('button[type="submit"]')
        page.wait_for_url("**/feed/**", timeout=30_000)
        self._save_cookies()
        self.log.info("✓ LinkedIn logged in")

    def post(self, post: Post) -> str | None:
        try:
            page = self._start()
            self.login()
            page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")

            # Click "Start a post"
            page.locator('button:has-text("Start a post")').first.click()
            time.sleep(2)

            # Type into the editor (the contenteditable div)
            editor = page.locator('div[contenteditable="true"]').first
            text = post.linkedin_text or post.caption
            editor.fill(text)
            time.sleep(1)

            # Optional: attach image
            if post.image_path and Path(post.image_path).exists():
                # LinkedIn upload button appears after the editor is focused
                page.locator('button[aria-label*="photo" i]').first.click()
                time.sleep(1)
                page.set_input_files('input[type="file"]', post.image_path)
                time.sleep(3)

            # Submit
            page.locator('button:has-text("Post")').last.click()
            time.sleep(4)

            # Grab the post URL from the feed (best-effort)
            url = page.url
            self.log.info(f"✓ LinkedIn posted: {url}")
            return url
        except Exception as e:
            self.log.exception(f"LinkedIn post failed: {e}")
            return None

    def fetch_comments(self, post_url: str) -> list[Comment]:
        # Skeleton: open post URL, wait for comments, scrape the comment list.
        # LinkedIn's comment DOM is heavy on CSS classes; expect to update
        # selectors every few months as their frontend changes.
        self.log.warning("fetch_comments not yet implemented for LinkedIn")
        return []

    def reply(self, post_url: str, comment: Comment, reply_text: str) -> bool:
        self.log.warning("reply not yet implemented for LinkedIn")
        return False
