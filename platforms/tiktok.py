"""TikTok publisher via Playwright.

⚠️ TikTok is the hardest platform to automate:
  - Their anti-bot detection is aggressive
  - The web UI for uploading is JS-heavy and changes often
  - Official Content Posting API requires app review + business verification

This file ships a Playwright-based uploader. For 15 posts/month at scheduled
times, it should work — but expect to update selectors a few times a year.

For video: this script expects the image to be a 9:16 PNG. If you want actual
videos, swap the upload step for a video file and add a TTS narration
generated via the AI providers we already have.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from core.config import settings
from core.db import Post
from platforms.base import BasePublisher, Comment


class TikTokPublisher(BasePublisher):
    name = "tiktok"
    SESSION_FILE = settings.data_dir / "tiktok_session.json"

    def login(self) -> None:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=True,
                args=["--disable-blink-features=AutomationControlled"],
            )
            ctx = browser.new_context(
                viewport={"width": 1280, "height": 900},
                user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                           "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            )
            if self.SESSION_FILE.exists():
                ctx.add_cookies(json.loads(self.SESSION_FILE.read_text()))
            page = ctx.new_page()
            page.goto("https://www.tiktok.com/upload", wait_until="domcontentloaded")
            if "login" in page.url or "signup" in page.url:
                raise RuntimeError(
                    "TikTok session expired — re-run scripts/tiktok_login.py"
                )
            browser.close()
        self.log.info("✓ TikTok session valid")

    def post(self, post: Post) -> str | None:
        from playwright.sync_api import sync_playwright
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    headless=True,
                    args=["--disable-blink-features=AutomationControlled"],
                )
                ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                if self.SESSION_FILE.exists():
                    ctx.add_cookies(json.loads(self.SESSION_FILE.read_text()))
                page = ctx.new_page()
                page.goto("https://www.tiktok.com/upload", wait_until="domcontentloaded")
                time.sleep(4)

                if not (post.image_path and Path(post.image_path).exists()):
                    self.log.error("TikTok needs a 9:16 asset")
                    browser.close()
                    return None

                page.set_input_files('input[type="file"]', post.image_path)
                time.sleep(6)  # upload takes a while

                caption = post.tiktok_caption or post.caption or ""
                try:
                    caption_box = page.locator('div[contenteditable="true"]').first
                    caption_box.click()
                    caption_box.fill(caption)
                except Exception as e:
                    self.log.warning(f"Caption fill failed: {e}")
                time.sleep(2)

                # Post button
                page.locator('button:has-text("Post")').first.click()
                time.sleep(8)

                # Try to grab the published URL
                url = page.url if "video" in page.url else None
                browser.close()
                self.log.info(f"✓ TikTok posted: {url}")
                return url
        except Exception as e:
            self.log.exception(f"TikTok post failed: {e}")
            return None

    def fetch_comments(self, post_url: str) -> list[Comment]:
        self.log.warning("fetch_comments not yet implemented for TikTok")
        return []

    def reply(self, post_url: str, comment: Comment, reply_text: str) -> bool:
        self.log.warning("reply not yet implemented for TikTok")
        return False
