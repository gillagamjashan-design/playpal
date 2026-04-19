import json
from typing import Optional
from fastapi import Request, Response
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from app.config import settings

_serializer = URLSafeTimedSerializer(settings.SESSION_SECRET_KEY)
COOKIE_NAME = "playpal_session"
COOKIE_MAX_AGE = 60 * 60 * 24 * 7  # 7 days


def get_google_oauth_url() -> str:
    """Build the Supabase Google OAuth redirect URL."""
    redirect_to = f"{settings.APP_BASE_URL}/auth/callback"
    return (
        f"{settings.SUPABASE_URL}/auth/v1/authorize"
        f"?provider=google"
        f"&redirect_to={redirect_to}"
    )


def set_session_cookie(response: Response, access_token: str, refresh_token: str) -> None:
    """Sign and store tokens in an httponly cookie."""
    payload = json.dumps({"access_token": access_token, "refresh_token": refresh_token})
    signed = _serializer.dumps(payload)
    response.set_cookie(
        key=COOKIE_NAME,
        value=signed,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=False,  # Set True in production with HTTPS
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME)


def get_tokens_from_cookie(request: Request) -> Optional[dict]:
    """Read and validate the session cookie. Returns dict with access/refresh tokens or None."""
    raw = request.cookies.get(COOKIE_NAME)
    if not raw:
        return None
    try:
        payload_str = _serializer.loads(raw, max_age=COOKIE_MAX_AGE)
        return json.loads(payload_str)
    except (BadSignature, SignatureExpired):
        return None
