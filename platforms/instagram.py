"""Instagram publisher via Playwright.

Two approaches:
  - Feed posts (single image): works, reasonable reliability
  - Stories / Reels: fragile, DOM changes often

If you have a Meta Business account with API approval, fill META_ACCESS_TOKEN
and INSTAGRAM_BUSINESS_ID in .env and we use the Graph API instead.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from core.config import settings
from core.db import Post
from platforms.base import BasePublisher, Comment


class InstagramPublisher(BasePublisher):
    name = "instagram"
    SESSION_FILE = settings.data_dir / "instagram_session.json"

    def __init__(self):
        super().__init__()
        self.use_api = bool(settings.meta_access_token and settings.instagram_business_id)
        if self.use_api:
            self.log.info("Using Meta Graph API for Instagram")

    def login(self) -> None:
        if self.use_api:
            return  # API auth via token, nothing to do
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            if self.SESSION_FILE.exists():
                ctx.add_cookies(json.loads(self.SESSION_FILE.read_text()))
            page = ctx.new_page()
            page.goto("https://www.instagram.com/", wait_until="domcontentloaded")
            if "login" in page.url:
                raise RuntimeError(
                    "IG session expired — re-run scripts/instagram_login.py"
                )
            browser.close()
        self.log.info("✓ Instagram session valid")

    def post(self, post: Post) -> str | None:
        if self.use_api:
            return self._post_api(post)
        return self._post_playwright(post)

    def _post_api(self, post: Post) -> str | None:
        """Graph API: 2-step (create container → publish).
        Only works for IG Business accounts with publish permission."""
        import requests
        if not (post.image_path and Path(post.image_path).exists()):
            self.log.error("Graph API needs a hosted image URL — upload first")
            return None
        # For simplicity here we use the local file as a URL; in production
        # you'd upload to a public CDN first.
        img_url = f"file://{post.image_path}"
        caption = post.instagram_caption or post.caption or ""
        try:
            # Step 1: create media container
            r = requests.post(
                f"https://graph.facebook.com/v20.0/{settings.instagram_business_id}/media",
                params={
                    "image_url": img_url,
                    "caption": caption,
                    "access_token": settings.meta_access_token,
                },
                timeout=60,
            )
            r.raise_for_status()
            creation_id = r.json()["id"]
            # Step 2: publish
            r = requests.post(
                f"https://graph.facebook.com/v20.0/{settings.instagram_business_id}/media_publish",
                params={"creation_id": creation_id,
                        "access_token": settings.meta_access_token},
                timeout=60,
            )
            r.raise_for_status()
            self.log.info(f"✓ IG posted via API: {r.json()}")
            return f"https://www.instagram.com/p/{r.json()['id']}"
        except Exception as e:
            self.log.exception(f"IG API post failed: {e}")
            return None

    def _post_playwright(self, post: Post) -> str | None:
        from playwright.sync_api import sync_playwright
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                if self.SESSION_FILE.exists():
                    ctx.add_cookies(json.loads(self.SESSION_FILE.read_text()))
                page = ctx.new_page()
                page.goto("https://www.instagram.com/", wait_until="domcontentloaded")
                time.sleep(3)

                # Click "Create" / "New post" (top-left plus icon)
                # The exact selector changes — keep these in sync with the IG web app.
                page.locator('svg[aria-label="New post"]').first.click()
                time.sleep(2)

                # Drag the file in (file input is hidden)
                if not (post.image_path and Path(post.image_path).exists()):
                    self.log.error("No image_path on post — IG requires an image")
                    browser.close()
                    return None
                page.set_input_files('input[type="file"]', post.image_path)
                time.sleep(3)

                # Crop / filter steps
                for btn_text in ["Next", "Next", "Next"]:
                    try:
                        page.locator(f'button:has-text("{btn_text}")').first.click()
                        time.sleep(2)
                    except Exception:
                        pass

                # Caption
                caption = post.instagram_caption or post.caption or ""
                page.locator('textarea[aria-label*="caption" i]').first.fill(caption)
                time.sleep(1)

                # Share
                page.locator('button:has-text("Share")').first.click()
                time.sleep(6)

                # Best-effort URL grab
                page.goto(f"https://www.instagram.com/{settings.instagram_username}/", wait_until="domcontentloaded")
                time.sleep(3)
                first_post = page.locator('a[href*="/p/"]').first
                url = first_post.get_attribute("href") if first_post else None
                browser.close()
                self.log.info(f"✓ IG posted (playwright): {url}")
                return url
        except Exception as e:
            self.log.exception(f"IG Playwright post failed: {e}")
            return None

    def fetch_comments(self, post_url: str) -> list[Comment]:
        # The Graph API exposes comments for Business accounts. Use that path.
        if not self.use_api:
            self.log.warning("Comment fetch on IG requires Graph API")
            return []
        import requests
        import re
        m = re.search(r"/p/([\w-]+)", post_url)
        if not m:
            return []
        shortcode = m.group(1)
        try:
            r = requests.get(
                f"https://graph.facebook.com/v20.0/{shortcode}/comments",
                params={"access_token": settings.meta_access_token, "fields": "id,username,text"},
                timeout=30,
            )
            r.raise_for_status()
            return [Comment(c["id"], c.get("username", "?"), c["text"])
                    for c in r.json().get("data", [])]
        except Exception as e:
            self.log.exception(f"IG fetch_comments failed: {e}")
            return []

    def reply(self, post_url: str, comment: Comment, reply_text: str) -> bool:
        if not self.use_api:
            return False
        import requests
        import re
        m = re.search(r"/p/([\w-]+)", post_url)
        if not m:
            return False
        shortcode = m.group(1)
        try:
            r = requests.post(
                f"https://graph.facebook.com/v20.0/{shortcode}/comments",
                params={"message": reply_text,
                        "access_token": settings.meta_access_token},
                timeout=30,
            )
            r.raise_for_status()
            return True
        except Exception as e:
            self.log.exception(f"IG reply failed: {e}")
            return False
