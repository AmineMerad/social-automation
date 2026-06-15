"""X / Twitter publisher.

Two paths:
  1) Official API via tweepy (needs $100/mo Basic tier — set creds in .env)
  2) Playwright fallback (free, but more fragile; uses stored session cookies)

The script picks path 1 automatically if all 4 API creds are set,
otherwise falls back to Playwright.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path

from core.config import settings
from core.db import Post
from platforms.base import BasePublisher, Comment

log = logging.getLogger(__name__)


class XPublisher(BasePublisher):
    name = "x"
    SESSION_FILE = settings.data_dir / "x_session.json"

    def __init__(self):
        super().__init__()
        self.use_api = all([
            settings.x_api_key, settings.x_api_secret,
            settings.x_access_token, settings.x_access_secret,
        ])
        if not self.use_api:
            log.info("X API creds missing — will use Playwright fallback")
        self._api = None

    def _api_client(self):
        if self._api:
            return self._api
        import tweepy
        self._api = tweepy.Client(
            consumer_key=settings.x_api_key,
            consumer_secret=settings.x_api_secret,
            access_token=settings.x_access_token,
            access_token_secret=settings.x_access_secret,
        )
        return self._api

    def login(self) -> None:
        if self.use_api:
            # API doesn't need a "login" step — keys are auth.
            try:
                me = self._api_client().get_me()
                log.info(f"✓ X API auth OK as @{me.data.username}")
            except Exception as e:
                raise RuntimeError(f"X API auth failed: {e}")
        else:
            # Playwright: load cookies, verify session, re-login if needed
            from playwright.sync_api import sync_playwright
            if not settings.x_bearer_token and not self.SESSION_FILE.exists():
                raise RuntimeError(
                    "No X API keys AND no saved session. Either set the 4 API "
                    "vars in .env, or run `python scripts/x_login.py` to save a session."
                )
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                if self.SESSION_FILE.exists():
                    import json
                    ctx.add_cookies(json.loads(self.SESSION_FILE.read_text()))
                page = ctx.new_page()
                page.goto("https://x.com/home", wait_until="domcontentloaded")
                if "login" in page.url:
                    raise RuntimeError("X session expired — re-run scripts/x_login.py")
                browser.close()
            log.info("✓ X session valid")

    def post(self, post: Post) -> str | None:
        text = post.x_text or (post.caption or "")[:280]
        if self.use_api:
            return self._post_api(text, post.image_path)
        return self._post_playwright(text, post.image_path)

    def _post_api(self, text: str, image_path: str | None) -> str | None:
        try:
            client = self._api_client()
            media_ids = []
            if image_path and Path(image_path).exists():
                # v1.1 media upload (still required even on v2 client)
                import tweepy
                auth = tweepy.OAuth1UserHandler(
                    settings.x_api_key, settings.x_api_secret,
                    settings.x_access_token, settings.x_access_secret,
                )
                api_v1 = tweepy.API(auth)
                media = api_v1.media_upload(filename=image_path)
                media_ids.append(media.media_id)
            resp = client.create_tweet(text=text, media_ids=media_ids or None)
            url = f"https://x.com/i/status/{resp.data['id']}"
            log.info(f"✓ X posted: {url}")
            return url
        except Exception as e:
            log.exception(f"X API post failed: {e}")
            return None

    def _post_playwright(self, text: str, image_path: str | None) -> str | None:
        from playwright.sync_api import sync_playwright
        import json
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                if self.SESSION_FILE.exists():
                    ctx.add_cookies(json.loads(self.SESSION_FILE.read_text()))
                page = ctx.new_page()
                page.goto("https://x.com/compose/post", wait_until="domcontentloaded")
                time.sleep(3)
                # The tweet box is a contenteditable div with a data-testid
                editor = page.locator('[data-testid="tweetTextarea_0"]').first
                editor.click()
                editor.fill(text)
                time.sleep(1)
                if image_path and Path(image_path).exists():
                    page.set_input_files('input[type="file"]', image_path)
                    time.sleep(3)
                page.locator('[data-testid="tweetButtonInline"]').first.click()
                time.sleep(4)
                url = page.url if "status" in page.url else None
                browser.close()
                log.info(f"✓ X posted (playwright): {url}")
                return url
        except Exception as e:
            log.exception(f"X Playwright post failed: {e}")
            return None

    def fetch_comments(self, post_url: str) -> list[Comment]:
        # Skeleton: parse tweet ID from URL, fetch via API, return list
        if not self.use_api:
            log.warning("Comment fetch for X needs API path")
            return []
        try:
            import re
            m = re.search(r"/status/(\d+)", post_url)
            if not m:
                return []
            tid = m.group(1)
            client = self._api_client()
            # NOTE: search_recent_tweets is for the 7-day window. For older
            # tweets you'd need the Academic or paid research tier.
            resp = client.search_recent_tweets(
                query=f"conversation_id:{tid}", max_results=100
            )
            if not resp.data:
                return []
            return [Comment(c.id, c.author_id or "?", c.text) for c in resp.data]
        except Exception as e:
            log.exception(f"X fetch_comments failed: {e}")
            return []

    def reply(self, post_url: str, comment: Comment, reply_text: str) -> bool:
        if not self.use_api:
            return False
        try:
            import re
            m = re.search(r"/status/(\d+)", post_url)
            if not m:
                return False
            tid = m.group(1)
            client = self._api_client()
            client.create_tweet(text=reply_text, in_reply_to_tweet_id=tid)
            return True
        except Exception as e:
            log.exception(f"X reply failed: {e}")
            return False
