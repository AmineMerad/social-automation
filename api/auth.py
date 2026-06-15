from fastapi import Header, HTTPException

from core.config import settings


async def verify_token(authorization: str | None = Header(None)) -> None:
    if not settings.dashboard_api_key:
        return
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing or invalid Authorization header")
    token = authorization.removeprefix("Bearer ").strip()
    if token != settings.dashboard_api_key:
        raise HTTPException(401, "Invalid API key")
