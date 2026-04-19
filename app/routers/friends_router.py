from fastapi import APIRouter, Request, Depends
from fastapi.responses import JSONResponse

from app.dependencies import get_current_user, get_db_client_for_user

router = APIRouter(prefix="/friends")


@router.get("")
async def list_friends(user: dict = Depends(get_current_user)):
    client = get_db_client_for_user(user["access_token"])
    result = client.table("friends").select("*").eq("owner_id", user["id"]).order("created_at").execute()
    return JSONResponse(result.data or [])


@router.post("")
async def add_friend(request: Request, user: dict = Depends(get_current_user)):
    """Add a friend + optionally their schedule. Body: {name, email, slots?: [...]}"""
    body = await request.json()
    name = body.get("name", "").strip()
    email = body.get("email", "").strip()
    slots = body.get("slots", [])

    if not name or not email:
        return JSONResponse({"error": "name and email required"}, status_code=400)

    client = get_db_client_for_user(user["access_token"])

    try:
        r = client.table("friends").insert({
            "owner_id": user["id"],
            "name": name,
            "email": email,
        }).execute()
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=409)

    friend = r.data[0] if r.data else {}
    friend_id = friend.get("id")

    # Save schedule if provided
    if friend_id and slots:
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

    return JSONResponse(friend)


@router.delete("/{friend_id}")
async def delete_friend(friend_id: str, user: dict = Depends(get_current_user)):
    client = get_db_client_for_user(user["access_token"])
    client.table("friends").delete().eq("id", friend_id).eq("owner_id", user["id"]).execute()
    return JSONResponse({"ok": True})


@router.get("/{friend_id}/schedule")
async def get_friend_schedule(friend_id: str, user: dict = Depends(get_current_user)):
    client = get_db_client_for_user(user["access_token"])
    result = client.table("schedules").select("*").eq("friend_id", friend_id).eq("owner_id", user["id"]).execute()
    return JSONResponse(result.data or [])


@router.post("/{friend_id}/schedule")
async def save_friend_schedule(friend_id: str, request: Request, user: dict = Depends(get_current_user)):
    body = await request.json()
    slots = body.get("slots", [])

    client = get_db_client_for_user(user["access_token"])
    client.table("schedules").delete().eq("friend_id", friend_id).eq("owner_id", user["id"]).execute()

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
