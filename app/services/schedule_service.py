from datetime import datetime, time, timedelta
from typing import Optional

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _time_from_str(t: str) -> time:
    """Parse 'HH:MM:SS' or 'HH:MM' into a time object."""
    parts = t.split(":")
    return time(int(parts[0]), int(parts[1]))


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def _time_str(t: time) -> str:
    return t.strftime("%H:%M")


def compute_free_slots(busy_slots: list[dict]) -> dict[int, list[dict]]:
    """
    Given a list of busy slots [{day_of_week, start_time, end_time}],
    return a dict mapping day_of_week -> list of free intervals.
    Day spans 6:00 to 23:00 (reasonable hangout window).
    """
    DAY_START = 6 * 60   # 6:00 AM
    DAY_END = 23 * 60    # 11:00 PM

    free_by_day: dict[int, list[dict]] = {}

    for day in range(7):
        day_busy = [
            s for s in busy_slots
            if s["day_of_week"] == day
        ]
        # Sort busy slots by start time
        day_busy.sort(key=lambda s: _minutes(_time_from_str(s["start_time"])))

        free = []
        cursor = DAY_START

        for slot in day_busy:
            slot_start = _minutes(_time_from_str(slot["start_time"]))
            slot_end = _minutes(_time_from_str(slot["end_time"]))
            if slot_start > cursor:
                free.append({"start": cursor, "end": slot_start})
            cursor = max(cursor, slot_end)

        if cursor < DAY_END:
            free.append({"start": cursor, "end": DAY_END})

        free_by_day[day] = free

    return free_by_day


def format_free_slots(name: str, free_by_day: dict[int, list[dict]]) -> str:
    """Format free slots into a readable string for the AI prompt."""
    lines = [f"=== {name} ==="]
    for day in range(7):
        slots = free_by_day.get(day, [])
        if not slots:
            lines.append(f"  {DAYS[day]}: Busy all day")
        else:
            slot_strs = []
            for s in slots:
                start_h, start_m = divmod(s["start"], 60)
                end_h, end_m = divmod(s["end"], 60)
                slot_strs.append(
                    f"Free {start_h:02d}:{start_m:02d}-{end_h:02d}:{end_m:02d}"
                )
            lines.append(f"  {DAYS[day]}: {', '.join(slot_strs)}")
    return "\n".join(lines)


async def build_schedule_context(owner_id: str, friends: list[dict], client) -> dict:
    """
    Query DB and build a structured schedule context for the AI agent.
    Returns: {
        "owner": {"name": ..., "free_by_day": ...},
        "friends": [{"id": ..., "name": ..., "free_by_day": ...}]
    }
    """
    # Owner schedule
    owner_schedules = client.table("schedules").select("*") \
        .eq("owner_id", owner_id).is_("friend_id", "null").execute()
    owner_busy = owner_schedules.data or []
    owner_free = compute_free_slots(owner_busy)

    # Friends' schedules
    friend_contexts = []
    for friend in friends:
        fid = friend["id"]
        f_schedules = client.table("schedules").select("*") \
            .eq("owner_id", owner_id).eq("friend_id", fid).execute()
        f_busy = f_schedules.data or []
        f_free = compute_free_slots(f_busy)
        friend_contexts.append({
            "id": fid,
            "name": friend["name"],
            "free_by_day": f_free,
        })

    return {
        "owner": {"free_by_day": owner_free},
        "friends": friend_contexts,
    }
