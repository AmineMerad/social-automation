"""Publish posts via the Outstand unified social API.

Connect accounts once in the Outstand dashboard, then set OUTSTAND_ACCOUNTS in
.env (e.g. x,linkedin,instagram,tiktok) or leave empty to auto-detect all.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from core.config import settings
from core.db import Post, PostPlatform
from core.outstand_client import OutstandClient, OutstandError
from platforms.base import BasePublisher, Comment

log = logging.getLogger(__name__)

# Our internal names → Outstand network identifiers
NETWORK_MAP = {
    "x": "x",
    "instagram": "instagram",
    "linkedin": "linkedin",
    "tiktok": "tiktok",
}

CAPTION_ATTR = {
    "x": "x_text",
    "instagram": "instagram_caption",
    "linkedin": "linkedin_text",
    "tiktok": "tiktok_caption",
}


class OutstandPublisher(BasePublisher):
    """Publishes to one platform through Outstand."""

    def __init__(self, platform: str):
        super().__init__()
        self.platform = platform
        self.name = f"outstand_{platform}"
        self._client: OutstandClient | None = None

    @property
    def client(self) -> OutstandClient:
        if self._client is None:
            self._client = OutstandClient()
        return self._client

    def login(self) -> None:
        accounts = self.client.list_social_accounts()
        network = NETWORK_MAP.get(self.platform, self.platform)
        connected = [a for a in accounts if (a.get("network") or "").lower() == network]
        if not connected:
            raise OutstandError(
                f"No Outstand account connected for {self.platform} ({network}). "
                "Connect it in the Outstand dashboard."
            )
        self.log.info(f"✓ Outstand ready for {self.platform} ({connected[0].get('username')})")

    def _resolve_accounts(self) -> list[str]:
        """Return Outstand account selectors for this platform."""
        if settings.outstand_accounts:
            wanted = {a.strip().lower() for a in settings.outstand_accounts.split(",") if a.strip()}
            network = NETWORK_MAP.get(self.platform, self.platform)
            if network in wanted or self.platform in wanted:
                return [network]
            return []

        return [NETWORK_MAP.get(self.platform, self.platform)]

    def _caption_for(self, post: Post) -> str:
        attr = CAPTION_ATTR.get(self.platform, "caption")
        text = getattr(post, attr, None) or post.caption or ""
        return text.strip()

    def _media_path_for(self, post: Post) -> str | None:
        if self.platform == "tiktok" and post.video_path:
            return post.video_path
        return post.image_path

    def post(self, post: Post) -> str | None:
        accounts = self._resolve_accounts()
        if not accounts:
            self.log.debug(f"Skipping {self.platform} — not in OUTSTAND_ACCOUNTS")
            return None

        content = self._caption_for(post)
        if not content:
            self.log.error(f"No caption for post {post.id} on {self.platform}")
            return None

        media_ids: list[str] = []
        media_path = self._media_path_for(post)
        if media_path:
            try:
                media_ids.append(self.client.upload_media(media_path))
            except OutstandError as e:
                self.log.error(f"Media upload failed: {e}")
                return None

        platform_config: dict = {}
        if self.platform == "tiktok":
            platform_config["tiktok"] = {"privacy_level": "PUBLIC_TO_EVERYONE"}

        scheduled_at = None
        if post.scheduled_for and post.scheduled_for > datetime.now(timezone.utc).replace(tzinfo=None):
            scheduled_at = post.scheduled_for.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")

        try:
            result = self.client.create_post(
                content=content,
                accounts=accounts,
                media_ids=media_ids or None,
                scheduled_at=scheduled_at,
                platform_config=platform_config or None,
            )
        except OutstandError as e:
            self.log.error(f"Outstand post failed: {e}")
            return None

        outstand_id = result.get("id")
        url = self._extract_platform_url(result)

        # Write PostPlatform record for extensibility
        try:
            from core import db as db_module
            with db_module.Session() as s:
                existing = s.query(PostPlatform).filter_by(
                    post_id=post.id, platform=self.platform,
                ).first()
                if not existing:
                    pr = PostPlatform(
                        post_id=post.id,
                        platform=self.platform,
                        text=self._caption_for(post),
                        posted=True,
                        post_url=url,
                    )
                    s.add(pr)
                    s.commit()
        except Exception as e:
            self.log.warning(f"PostPlatform write failed (non-fatal): {e}")

        self.log.info(f"✓ Outstand post {outstand_id} for {self.platform}: {url or 'pending'}")
        return url or f"outstand://post/{outstand_id}"

    def _extract_platform_url(self, result: dict) -> str | None:
        network = NETWORK_MAP.get(self.platform, self.platform)
        for acct in result.get("socialAccounts") or []:
            if (acct.get("network") or "").lower() != network:
                continue
            pid = acct.get("platformPostId")
            if pid:
                return self._platform_url(network, pid, acct.get("username"))
        return None

    @staticmethod
    def _platform_url(network: str, platform_post_id: str, username: str | None) -> str:
        if network == "x":
            handle = (username or "i").lstrip("@")
            return f"https://x.com/{handle}/status/{platform_post_id}"
        if network == "linkedin":
            return f"https://www.linkedin.com/feed/update/{platform_post_id}"
        if network == "instagram":
            return f"https://www.instagram.com/p/{platform_post_id}"
        if network == "tiktok":
            return f"https://www.tiktok.com/@{(username or 'user').lstrip('@')}/video/{platform_post_id}"
        return platform_post_id

    def fetch_comments(self, post_url: str) -> list[Comment]:
        raise NotImplementedError("Outstand comment fetch not wired yet — disable AUTO_REPLY or use dashboard")

    def reply(self, post_url: str, comment: Comment, reply_text: str) -> bool:
        raise NotImplementedError("Outstand comment reply not wired yet")
