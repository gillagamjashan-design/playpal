from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.dependencies import get_current_user, get_db_client_for_user

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, user: dict = Depends(get_current_user)):
    client = get_db_client_for_user(user["access_token"])

    # Check onboarding
    user_row = client.table("users").select("onboarding_done, display_name, avatar_url").eq("id", user["id"]).single().execute()
    if not user_row.data or not user_row.data.get("onboarding_done"):
        return RedirectResponse("/onboarding", status_code=302)

    display_name = user_row.data.get("display_name", user["email"])
    avatar_url = user_row.data.get("avatar_url", "")

    # Load friends
    friends_result = client.table("friends").select("*").eq("owner_id", user["id"]).order("created_at").execute()
    friends = friends_result.data or []

    # Load most recent hangout
    hangout_result = client.table("hangouts").select("*").eq("owner_id", user["id"]).order("created_at", desc=True).limit(1).execute()
    latest_hangout = hangout_result.data[0] if hangout_result.data else None

    # Past hangouts (excluding latest)
    past_result = client.table("hangouts").select("*").eq("owner_id", user["id"]).order("created_at", desc=True).range(1, 10).execute()
    past_hangouts = past_result.data or []

    return templates.TemplateResponse(request, "dashboard.html", {
        "user": user,
        "display_name": display_name,
        "avatar_url": avatar_url,
        "friends": friends,
        "latest_hangout": latest_hangout,
        "past_hangouts": past_hangouts,
    })
