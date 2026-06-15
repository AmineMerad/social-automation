"""Thin REST client for the Outstand unified social API."""
from __future__ import annotations

import logging
import mimetypes
from pathlib import Path

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

from core.config import settings

log = logging.getLogger(__name__)


class OutstandError(RuntimeError):
    pass


class OutstandClient:
    BASE_URL = "https://api.outstand.so"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or settings.outstand_api_key
        if not self.api_key:
            raise OutstandError("OUTSTAND_API_KEY missing — fill .env first")

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _request(self, method: str, path: str, **kwargs) -> dict:
        url = f"{self.BASE_URL}{path}"
        resp = requests.request(method, url, headers=self._headers(), timeout=120, **kwargs)
        try:
            data = resp.json()
        except Exception:
            resp.raise_for_status()
            raise OutstandError(f"Non-JSON response from {path}: {resp.text[:200]}")
        if not resp.ok:
            msg = data.get("error") or data.get("message") or resp.text[:200]
            raise OutstandError(f"Outstand {method} {path} failed ({resp.status_code}): {msg}")
        return data

    def list_social_accounts(self) -> list[dict]:
        data = self._request("GET", "/v1/social-accounts")
        return data.get("data") or []

    def upload_media(self, file_path: Path) -> str:
        """Upload a local file; return Outstand media id for use in posts."""
        file_path = Path(file_path)
        if not file_path.exists():
            raise OutstandError(f"Media file not found: {file_path}")

        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        payload = {"filename": file_path.name, "content_type": content_type}
        data = self._request("POST", "/v1/media/upload", json=payload)
        upload_info = data.get("data") or {}
        media_id = upload_info.get("id")
        upload_url = upload_info.get("upload_url")
        if not media_id or not upload_url:
            raise OutstandError(f"Unexpected upload response: {data}")

        raw = file_path.read_bytes()
        put = requests.put(
            upload_url,
            data=raw,
            headers={"Content-Type": content_type},
            timeout=300,
        )
        if not put.ok:
            raise OutstandError(f"Media PUT failed ({put.status_code}): {put.text[:200]}")

        confirm = self._request(
            "POST",
            f"/v1/media/{media_id}/confirm",
            json={"size": len(raw)},
        )
        confirmed = confirm.get("data") or {}
        log.info(f"Uploaded media {media_id} ({file_path.name}, {len(raw) // 1024} KB)")
        return str(media_id)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=15))
    def create_post(
        self,
        *,
        content: str,
        accounts: list[str],
        media_ids: list[str] | None = None,
        scheduled_at: str | None = None,
        platform_config: dict | None = None,
    ) -> dict:
        """Create a post. `accounts` uses Outstand network names or usernames."""
        container: dict = {"content": content}
        if media_ids:
            container["mediaIds"] = media_ids

        body: dict = {
            "containers": [container],
            "accounts": accounts,
        }
        if scheduled_at:
            body["scheduledAt"] = scheduled_at
        if platform_config:
            body.update(platform_config)

        data = self._request("POST", "/v1/posts/", json=body)
        return data.get("post") or data.get("data") or data

    def get_post(self, post_id: str) -> dict:
        data = self._request("GET", f"/v1/posts/{post_id}")
        return data.get("post") or data
