from fastapi import APIRouter, Request, Depends
from fastapi.responses import JSONResponse

from app.dependencies import get_current_user, get_db_client_for_user
from app.services.ai_agent import generate_hangout_plan
from app.services.schedule_service import build_schedule_context

router = APIRouter(prefix="/hangouts")


@router.post("/generate")
async def generate_hangout(request: Request, user: dict = Depends(get_current_user)):
    """Ask the AI agent to plan a hangout based on everyone's schedules."""
    client = get_db_client_for_user(user["access_token"])

    # Get display name
    user_row = client.table("users").select("display_name").eq("id", user["id"]).single().execute()
    owner_name = user_row.data.get("display_name", user["email"]) if user_row.data else user["email"]

    # Get friends
    friends_result = client.table("friends").select("*").eq("owner_id", user["id"]).execute()
    friends = friends_result.data or []

    if not friends:
        return JSONResponse({"error": "Add some friends first before planning a hangout!"}, status_code=400)

    # Build schedule context
    try:
        schedule_context = await build_schedule_context(user["id"], friends, client)
    except Exception as e:
        return JSONResponse({"error": f"Could not load schedules: {str(e)}"}, status_code=500)

    # Call AI agent
    try:
        result = await generate_hangout_plan(owner_name, friends, schedule_context)
    except (TimeoutError, RuntimeError) as e:
        return JSONResponse({"error": str(e)}, status_code=504)
    except Exception as e:
        return JSONResponse({"error": f"AI agent failed: {str(e)}"}, status_code=500)

    if "error" in result:
        return JSONResponse(result, status_code=200)

    # Save to DB
    friend_ids = [f["id"] for f in friends]
    try:
        saved = client.table("hangouts").insert({
            "owner_id": user["id"],
            "friend_ids": friend_ids,
            "proposed_date": result["proposed_date"],
            "start_time": result["start_time"],
            "end_time": result["end_time"],
            "suggested_activity": result.get("suggested_activity", ""),
            "ai_message": result["message"],
            "raw_ai_response": result,
        }).execute()
        hangout = saved.data[0] if saved.data else result
    except Exception:
        hangout = result

    return JSONResponse(hangout)


@router.get("")
async def list_hangouts(user: dict = Depends(get_current_user)):
    client = get_db_client_for_user(user["access_token"])
    result = client.table("hangouts").select("*").eq("owner_id", user["id"]).order("created_at", desc=True).limit(20).execute()
    return JSONResponse(result.data or [])
