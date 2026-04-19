import base64
import json
import time
import urllib.parse

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from app.auth import set_session_cookie, clear_session_cookie, get_tokens_from_cookie
from app.config import settings
from app.dependencies import get_db_client_for_user

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def _decode_jwt(token: str) -> dict:
    try:
        payload_b64 = token.split(".")[1]
        payload_b64 += "=" * (4 - len(payload_b64) % 4)
        return json.loads(base64.urlsafe_b64decode(payload_b64))
    except Exception:
        return {}


@router.get("/", include_in_schema=False)
async def root(request: Request):
    tokens = get_tokens_from_cookie(request)
    if not tokens:
        return RedirectResponse("/login", status_code=302)
    return RedirectResponse("/dashboard", status_code=302)


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    tokens = get_tokens_from_cookie(request)
    if tokens:
        return RedirectResponse("/dashboard", status_code=302)
    return templates.TemplateResponse(request, "login.html")


@router.get("/auth/login")
async def auth_login():
    """Start Google OAuth (implicit flow — tokens returned in hash fragment)."""
    redirect_to = f"{settings.APP_BASE_URL}/auth/callback"
    oauth_url = (
        f"{settings.SUPABASE_URL}/auth/v1/authorize"
        f"?provider=google"
        f"&redirect_to={urllib.parse.quote(redirect_to)}"
    )
    return RedirectResponse(oauth_url, status_code=302)


@router.get("/auth/callback", response_class=HTMLResponse)
async def auth_callback(request: Request):
    """Serve the JS page that reads tokens from the URL hash and POSTs them to /auth/session."""
    return templates.TemplateResponse(request, "auth_callback.html")


@router.post("/auth/session")
async def auth_session(request: Request):
    """
    Receive access_token + refresh_token from the client-side callback page.
    Set the session cookie and return a redirect URL.
    """
    body = await request.json()
    access_token = body.get("access_token", "")
    refresh_token = body.get("refresh_token", "")

    if not access_token:
        return JSONResponse({"error": "no token"}, status_code=400)

    payload = _decode_jwt(access_token)
    user_id = payload.get("sub")
    exp = payload.get("exp", 0)

    if not user_id or (exp and time.time() > exp):
        return JSONResponse({"error": "invalid token"}, status_code=401)

    # Check if onboarding is done
    onboarding_done = False
    try:
        db = get_db_client_for_user(access_token)
        result = db.table("users").select("onboarding_done").eq("id", user_id).single().execute()
        onboarding_done = result.data.get("onboarding_done", False) if result.data else False
    except Exception:
        onboarding_done = False

    redirect_url = "/dashboard" if onboarding_done else "/onboarding"
    response = JSONResponse({"redirect": redirect_url})
    set_session_cookie(response, access_token, refresh_token)
    return response


@router.get("/logout")
async def logout():
    response = RedirectResponse("/login", status_code=302)
    clear_session_cookie(response)
    return response
