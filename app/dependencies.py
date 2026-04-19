import base64
import json
import time
from fastapi import Request, HTTPException
from supabase import Client, create_client
from app.auth import get_tokens_from_cookie
from app.config import settings


def _decode_jwt(token: str) -> dict:
    """
    Decode JWT payload without a network call.
    Safe here because the token came from our own signed session cookie.
    """
    try:
        payload_b64 = token.split(".")[1]
        payload_b64 += "=" * (4 - len(payload_b64) % 4)
        return json.loads(base64.urlsafe_b64decode(payload_b64))
    except Exception:
        return {}


def get_current_user(request: Request) -> dict:
    """
    Reads and validates the session cookie locally (no Supabase network call).
    Extracts user id + email from the JWT payload.
    """
    tokens = get_tokens_from_cookie(request)
    if not tokens:
        raise HTTPException(status_code=307, headers={"Location": "/login"})

    payload = _decode_jwt(tokens["access_token"])
    user_id = payload.get("sub")
    email = payload.get("email", "")
    exp = payload.get("exp", 0)

    if not user_id:
        raise HTTPException(status_code=307, headers={"Location": "/login"})

    # Reject clearly expired tokens
    if exp and time.time() > exp:
        raise HTTPException(status_code=307, headers={"Location": "/login"})

    return {
        "id": user_id,
        "email": email,
        "access_token": tokens["access_token"],
        "refresh_token": tokens["refresh_token"],
    }


def get_db_client_for_user(access_token: str) -> Client:
    """
    Returns a Supabase client with the user's JWT set as the auth header.
    Uses postgrest.auth() instead of set_session() — no network call.
    """
    client = create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)
    client.postgrest.auth(access_token)
    return client
