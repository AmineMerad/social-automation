"""Image and video generation via Higgsfield API.

Get credentials at https://cloud.higgsfield.ai — set HF_API_KEY + HF_API_SECRET
or HIGGSFIELD_API_KEY + HIGGSFIELD_API_SECRET in .env."""
from __future__ import annotations

import logging
import os
import time
import uuid
from pathlib import Path

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

from core.config import settings

log = logging.getLogger(__name__)

# Lazy import — only required when generating media
_hf = None


def _ensure_hf_credentials() -> None:
    key = settings.higgsfield_api_key
    secret = settings.higgsfield_api_secret
    if not key or not secret:
        raise RuntimeError(
            "HIGGSFIELD_API_KEY and HIGGSFIELD_API_SECRET missing — fill .env first"
        )
    os.environ.setdefault("HF_API_KEY", key)
    os.environ.setdefault("HF_API_SECRET", secret)


def _client():
    global _hf
    if _hf is None:
        _ensure_hf_credentials()
        import higgsfield_client
        _hf = higgsfield_client
    return _hf


# Platform aspect ratios → Higgsfield aspect_ratio strings
ASPECT = {
    "x": "16:9",
    "linkedin": "1:1",
    "instagram": "1:1",
    "tiktok": "9:16",
    "master": "1:1",
}


def _extract_image_url(result: dict) -> str:
    if images := result.get("images"):
        return images[0]["url"]
    if jobs := result.get("jobs"):
        for job in jobs:
            if raw := (job.get("results") or {}).get("raw"):
                return raw["url"]
    raise RuntimeError(f"No image URL in Higgsfield response: {list(result.keys())}")


def _extract_video_url(result: dict) -> str:
    if video := result.get("video"):
        return video["url"]
    if videos := result.get("videos"):
        return videos[0]["url"]
    if jobs := result.get("jobs"):
        for job in jobs:
            if raw := (job.get("results") or {}).get("raw"):
                return raw["url"]
    raise RuntimeError(f"No video URL in Higgsfield response: {list(result.keys())}")


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=3, max=30))
def generate_image(
    prompt: str,
    output_path: Path | None = None,
    aspect_ratio: str = "1:1",
    model: str | None = None,
) -> Path:
    """Text-to-image via Higgsfield. Saves locally and returns path."""
    hf = _client()
    model = model or settings.higgsfield_image_model

    if output_path is None:
        output_path = settings.assets_dir / f"img_{int(time.time())}_{uuid.uuid4().hex[:6]}.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    log.info(f"Higgsfield image: model={model} aspect={aspect_ratio} prompt={prompt[:80]!r}...")

    result = hf.subscribe(
        model,
        arguments={
            "prompt": prompt,
            "aspect_ratio": aspect_ratio,
            "resolution": settings.higgsfield_image_resolution,
        },
    )
    url = _extract_image_url(result)
    img = requests.get(url, timeout=120)
    img.raise_for_status()
    output_path.write_bytes(img.content)
    log.info(f"Saved image: {output_path} ({len(img.content) // 1024} KB)")
    return output_path


@retry(stop=stop_after_attempt(2), wait=wait_exponential(min=5, max=45))
def generate_video_from_image(
    image_path: Path,
    prompt: str,
    output_path: Path | None = None,
    model: str | None = None,
) -> Path:
    """Image-to-video for TikTok/Reels. Uploads source image, animates, saves MP4."""
    hf = _client()
    model = model or settings.higgsfield_video_model
    image_path = Path(image_path)

    if output_path is None:
        output_path = settings.assets_dir / f"vid_{int(time.time())}_{uuid.uuid4().hex[:6]}.mp4"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    log.info(f"Higgsfield video: model={model} from={image_path.name}")

    image_url = hf.upload_file(str(image_path))
    result = hf.subscribe(
        model,
        arguments={
            "prompt": prompt,
            "input_images": [{"type": "image_url", "image_url": image_url}],
            "aspect_ratio": "9:16",
        },
    )
    url = _extract_video_url(result)
    vid = requests.get(url, timeout=300)
    vid.raise_for_status()
    output_path.write_bytes(vid.content)
    log.info(f"Saved video: {output_path} ({len(vid.content) // 1024} KB)")
    return output_path


def generate_post_media(
    image_prompt: str,
    post_id: int,
    *,
    video_prompt: str | None = None,
    generate_tiktok_video: bool = True,
) -> dict[str, Path]:
    """Generate master image + optional TikTok video for a post."""
    out: dict[str, Path] = {}

    master = settings.assets_dir / f"post_{post_id}_master.png"
    generate_image(image_prompt, output_path=master, aspect_ratio=ASPECT["master"])
    out["master"] = master

    if generate_tiktok_video and settings.higgsfield_video_enabled:
        motion = video_prompt or (
            f"Subtle cinematic motion. {image_prompt[:200]}. "
            "Professional fintech aesthetic, smooth camera drift."
        )
        video = settings.assets_dir / f"post_{post_id}_tiktok.mp4"
        try:
            # Use 9:16 still for TikTok source if we add per-platform images later
            tiktok_still = settings.assets_dir / f"post_{post_id}_tiktok_frame.png"
            generate_image(image_prompt, output_path=tiktok_still, aspect_ratio=ASPECT["tiktok"])
            out["tiktok_frame"] = tiktok_still
            generate_video_from_image(tiktok_still, motion, output_path=video)
            out["tiktok"] = video
        except Exception as e:
            log.warning(f"TikTok video gen failed, will post image instead: {e}")

    return out


@retry(stop=stop_after_attempt(2), wait=wait_exponential(min=5, max=45))
def generate_video_from_prompt(
    prompt: str,
    output_path: Path | None = None,
    model: str | None = None,
) -> Path:
    """Text-to-video via Higgsfield. Creates a text-overlay placeholder image
    (no AI image model) and animates it with image-to-video.

    The placeholder uses brand colors so the video feels on-brand even without
    a generated image."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        raise RuntimeError("Pillow required for text-to-video placeholder — pip install Pillow")

    if output_path is None:
        output_path = settings.assets_dir / f"vid_{int(time.time())}_{uuid.uuid4().hex[:6]}.mp4"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    bg_color = settings.brand_primary_hex or "00CC99"
    bg_color = bg_color.lstrip("#")
    try:
        r, g, b = int(bg_color[:2], 16), int(bg_color[2:4], 16), int(bg_color[4:6], 16)
    except ValueError:
        r, g, b = 0, 204, 153

    placeholder = settings.assets_dir / f"placeholder_{uuid.uuid4().hex[:6]}.png"
    img = Image.new("RGB", (1080, 1920), (r, g, b))
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 48)
    except OSError:
        font = ImageFont.load_default()

    lines = [s.strip() + "." for s in prompt.split(". ") if s.strip()]
    text = "\n".join(lines[:6])

    bbox = draw.multiline_textbbox((0, 0), text, font=font)
    tx = (img.width - bbox[2]) / 2
    ty = (img.height - bbox[3]) / 2
    draw.multiline_text((tx, ty), text, fill=(255, 255, 255), font=font, align="center")
    placeholder.parent.mkdir(parents=True, exist_ok=True)
    img.save(placeholder, "PNG")

    try:
        result = generate_video_from_image(
            placeholder,
            f"Cinematic motion, slow zoom in. {prompt}",
            output_path=output_path,
            model=model,
        )
        return result
    finally:
        placeholder.unlink(missing_ok=True)
