import json
from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.dependencies import get_current_user, get_db_client_for_user

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/onboarding", response_class=HTMLResponse)
async def onboarding_page(request: Request, user: dict = Depends(get_current_user)):
    client = get_db_client_for_user(user["access_token"])
    result = client.table("users").select("onboarding_done, display_name").eq("id", user["id"]).single().execute()
    if result.data and result.data.get("onboarding_done"):
        return RedirectResponse("/dashboard", status_code=302)
    display_name = result.data.get("display_name", "") if result.data else ""
    return templates.TemplateResponse(request, "onboarding.html", {
        "user": user,
        "display_name": display_name,
    })


@router.post("/onboarding/friends")
async def save_friends(request: Request, user: dict = Depends(get_current_user)):
    """Save friend list. Body: JSON list of {name, email}."""
    body = await request.json()
    friends = body.get("friends", [])
    if not friends:
        return JSONResponse({"error": "No friends provided"}, status_code=400)

    client = get_db_client_for_user(user["access_token"])

    # Clear existing friends and re-insert so the list matches exactly what was submitted
    client.table("friends").delete().eq("owner_id", user["id"]).execute()

    for f in friends:
        name = f.get("name", "").strip()
        email = f.get("email", "").strip() or None
        if not name:
            continue
        try:
            if email:
                client.table("friends").upsert({
                    "owner_id": user["id"],
                    "name": name,
                    "email": email,
                }, on_conflict="owner_id,email").execute()
            else:
                client.table("friends").insert({
                    "owner_id": user["id"],
                    "name": name,
                }).execute()
        except Exception as e:
            print(f"[friends] insert error: {e}")

    # Query back to get IDs (insert return data is unreliable with RLS)
    result = client.table("friends").select("*").eq("owner_id", user["id"]).order("created_at").execute()
    saved = result.data or []
    return JSONResponse({"saved": saved, "count": len(saved)})


@router.post("/onboarding/schedule")
async def save_owner_schedule(request: Request, user: dict = Depends(get_current_user)):
    """Save the owner's schedule. Body: {slots: [{day_of_week, start_time, end_time, label}]}"""
    body = await request.json()
    slots = body.get("slots", [])

    client = get_db_client_for_user(user["access_token"])

    # Delete existing owner schedule and replace
    client.table("schedules").delete().eq("owner_id", user["id"]).is_("friend_id", "null").execute()

    for slot in slots:
        client.table("schedules").insert({
            "owner_id": user["id"],
            "friend_id": None,
            "day_of_week": slot["day_of_week"],
            "start_time": slot["start_time"],
            "end_time": slot["end_time"],
            "label": slot.get("label", ""),
            "is_busy": True,
        }).execute()

    return JSONResponse({"ok": True})


@router.post("/onboarding/friend-schedule")
async def save_friend_schedule(request: Request, user: dict = Depends(get_current_user)):
    """Save one friend's schedule. Body: {friend_id, slots: [...]}"""
    body = await request.json()
    friend_id = body.get("friend_id")
    slots = body.get("slots", [])

    if not friend_id:
        return JSONResponse({"error": "friend_id required"}, status_code=400)

    client = get_db_client_for_user(user["access_token"])

    # Verify friend belongs to this user
    fr = client.table("friends").select("id").eq("id", friend_id).eq("owner_id", user["id"]).single().execute()
    if not fr.data:
        return JSONResponse({"error": "Friend not found"}, status_code=404)

    # Replace existing schedule for this friend
    client.table("schedules").delete().eq("owner_id", user["id"]).eq("friend_id", friend_id).execute()

    for slot in slots:
        client.table("schedules").insert({
            "owner_id": user["id"],
            "friend_id": friend_id,
            "day_of_week": slot["day_of_week"],
            "start_time": slot["start_time"],
            "end_time": slot["end_time"],
            "label": slot.get("label", ""),
            "is_busy": True,
        }).execute()

    return JSONResponse({"ok": True})


@router.post("/onboarding/complete")
async def complete_onboarding(request: Request, user: dict = Depends(get_current_user)):
    """Mark onboarding as done and redirect to dashboard."""
    client = get_db_client_for_user(user["access_token"])
    client.table("users").update({"onboarding_done": True}).eq("id", user["id"]).execute()
    return JSONResponse({"redirect": "/dashboard"})
