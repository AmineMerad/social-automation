"""Cloudflare R2 client — S3-compatible object storage for brand assets and generated media.

Usage:
    from integrations.cloudflare import R2Client
    r2 = R2Client()
    url = r2.upload("brand/images/logo.png", local_path)
    assets = r2.list("brand/")
    r2.download("generated/post_42.png", local_path)
"""
from __future__ import annotations

import io
import logging
import mimetypes
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

from core.config import settings

log = logging.getLogger(__name__)


class R2Error(RuntimeError):
    pass


class R2Client:
    """Thin wrapper around boto3 S3 for Cloudflare R2."""

    def __init__(
        self,
        account_id: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        bucket: str | None = None,
        public_url: str | None = None,
        region: str = "auto",
    ):
        self.account_id = account_id or settings.r2_account_id
        self.access_key = access_key or settings.r2_access_key
        self.secret_key = secret_key or settings.r2_secret_key
        self.bucket = bucket or settings.r2_bucket_name
        self.public_url = public_url or settings.r2_public_url
        self.region = region or settings.r2_region
        self._client = None

    @property
    def client(self):
        if self._client is None:
            if not self.access_key or not self.secret_key:
                raise R2Error(
                    "R2_ACCESS_KEY and R2_SECRET_KEY required — fill .env"
                )
            if not self.account_id:
                raise R2Error("R2_ACCOUNT_ID required — fill .env")
            import boto3
            self._client = boto3.client(
                "s3",
                endpoint_url=f"https://{self.account_id}.r2.cloudflarestorage.com",
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key,
                region_name=self.region,
            )
        return self._client

    def upload(
        self,
        key: str,
        data: Path | bytes | BinaryIO,
        content_type: str | None = None,
        *,
        make_public: bool = True,
    ) -> str:
        """Upload to R2. Returns the public URL if available, else the key."""
        if isinstance(data, Path):
            content_type = content_type or mimetypes.guess_type(data.name)[0] or "application/octet-stream"
            body = data.read_bytes()
        elif isinstance(data, bytes):
            body = data
            content_type = content_type or "application/octet-stream"
        else:
            body = data.read()
            content_type = content_type or "application/octet-stream"

        extra = {"ContentType": content_type}
        if make_public:
            extra["ACL"] = "public-read"

        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=body,
            **extra,
        )
        log.info(f"Uploaded r2://{self.bucket}/{key} ({len(body) // 1024} KB)")

        if self.public_url:
            return f"{self.public_url.rstrip('/')}/{key}"
        return key

    def download(self, key: str, dest: Path | None = None) -> bytes:
        """Download from R2. If dest is provided, write to file."""
        resp = self.client.get_object(Bucket=self.bucket, Key=key)
        body = resp["Body"].read()
        if dest:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(body)
            log.info(f"Downloaded r2://{self.bucket}/{key} → {dest}")
        return body

    def list(self, prefix: str = "") -> list[dict]:
        """List objects under prefix. Returns list of {key, size, modified}."""
        resp = self.client.list_objects_v2(Bucket=self.bucket, Prefix=prefix)
        objects = resp.get("Contents", [])
        return [
            {
                "key": o["Key"],
                "size": o["Size"],
                "modified": o["LastModified"].isoformat() if o.get("LastModified") else "",
            }
            for o in objects
        ]

    def delete(self, key: str) -> None:
        """Delete an object from R2."""
        self.client.delete_object(Bucket=self.bucket, Key=key)
        log.info(f"Deleted r2://{self.bucket}/{key}")

    def public_url_for(self, key: str) -> str:
        """Return the public URL for a key (requires public_url configured)."""
        if self.public_url:
            return f"{self.public_url.rstrip('/')}/{key}"
        raise R2Error("R2_PUBLIC_URL not configured — cannot generate public URL")

    def sync_directory(self, local_dir: Path, prefix: str, *, delete_extra: bool = False) -> int:
        """Upload all files from a local directory to R2. Returns count uploaded."""
        if not local_dir.is_dir():
            raise R2Error(f"Not a directory: {local_dir}")

        count = 0
        for f in sorted(local_dir.iterdir()):
            if f.is_file():
                key = f"{prefix.rstrip('/')}/{f.name}"
                self.upload(key, f)
                count += 1
        log.info(f"Synced {count} files from {local_dir} → r2://{self.bucket}/{prefix}")
        return count
