import asyncio
import json
import os
from datetime import date, timedelta

from app.services.schedule_service import format_free_slots

TIMEOUT_SECONDS = 120


async def _call_claude(system_prompt: str, user_prompt: str) -> str:
    """
    Spawn `claude --print` directly as an async subprocess.
    Passes the prompt via stdin so there's no ARG_MAX length limit.
    Strips CLAUDECODE env vars to avoid nested-session conflicts.
    """
    env = os.environ.copy()
    env.pop("CLAUDECODE", None)
    env.pop("CLAUDE_CODE_SESSION", None)
    env.pop("CLAUDE_CODE_ENTRYPOINT", None)
    # Don't forward a local proxy URL — the subprocess should hit Anthropic directly
    # using its own OAuth credentials (the proxy only handles /v1/messages, not model
    # listing or other endpoints that the CLI checks, causing "model not found" errors).
    env.pop("ANTHROPIC_BASE_URL", None)
    # Strip placeholder/invalid API key so CLI falls back to its own OAuth credentials
    env.pop("ANTHROPIC_API_KEY", None)

    args = [
        "claude",
        "--print",
        "--dangerously-skip-permissions",
        "--no-session-persistence",
        "--model", "claude-sonnet-4-6",
        "--system-prompt", system_prompt,
    ]

    print(f"[ai] spawning claude subprocess, args={args[:4]}")
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
        cwd="/tmp",  # neutral dir — avoids CLAUDE.md discovery in workspace
    )
    print(f"[ai] claude pid={proc.pid}")

    try:
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(user_prompt.encode()),
            timeout=TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        proc.kill()
        stderr_partial = b""
        try:
            _, stderr_partial = await asyncio.wait_for(proc.communicate(), timeout=2)
        except Exception:
            await proc.wait()
        print(f"[ai] TIMEOUT after {TIMEOUT_SECONDS}s. stderr: {stderr_partial.decode()[:500]}")
        raise TimeoutError(f"Claude took longer than {TIMEOUT_SECONDS}s. Try again.")

    print(f"[ai] claude finished, returncode={proc.returncode}, stdout_len={len(stdout)}, stderr_len={len(stderr)}")
    if stderr:
        print(f"[ai] stderr: {stderr.decode()[:600]}")
    if proc.returncode != 0:
        print(f"[ai] stdout on failure: {stdout.decode()[:600]}")
        err = (stderr.decode() or stdout.decode())[:400]
        if any(w in err.lower() for w in ["not logged in", "auth", "unauthorized"]):
            raise RuntimeError("Claude CLI is not authenticated. Run `claude` in a terminal and log in.")
        if any(w in err.lower() for w in ["rate limit", "usage limit", "too many"]):
            raise RuntimeError("Usage limit reached. Try again later.")
        raise RuntimeError(f"Claude exited with code {proc.returncode}: {err}")

    return stdout.decode()


def _build_prompt(owner_name: str, friends: list[dict], schedule_context: dict) -> tuple[str, str]:
    today = date.today()

    system_prompt = (
        "You are PlayPal, a hangout planning assistant. "
        f"Today is {today.strftime('%A, %B %d, %Y')}. "
        "All times are in the same timezone. "
        "Respond ONLY with valid JSON — no markdown, no explanation."
    )

    schedule_lines = [format_free_slots(owner_name, schedule_context["owner"]["free_by_day"])]
    for f in schedule_context["friends"]:
        schedule_lines.append(format_free_slots(f["name"], f["free_by_day"]))

    all_names = ", ".join([owner_name] + [f["name"] for f in friends])
    date_from = today.strftime("%Y-%m-%d")
    date_to = (today + timedelta(days=14)).strftime("%Y-%m-%d")

    user_prompt = f"""Schedules for {all_names}:

{chr(10).join(schedule_lines)}

Find the soonest slot between {date_from} and {date_to} when ALL are free for 2+ hours. Prefer afternoon/evening.

Reply with ONLY this JSON (no other text):
{{
  "proposed_date": "YYYY-MM-DD",
  "start_time": "HH:MM",
  "end_time": "HH:MM",
  "suggested_activity": "short activity name",
  "message": "Casual group message from {owner_name}. Include date, time, activity, everyone's names. Max 3 sentences."
}}

If no slot exists in the next 14 days:
{{
  "error": "no_slot_found",
  "message": "Hey everyone! Couldn't find a common free time in the next 2 weeks — let's coordinate manually!"
}}"""

    return system_prompt, user_prompt


def _parse_json(raw: str) -> dict:
    raw = raw.strip()
    # Strip markdown code fences if present
    if "```" in raw:
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    # Find the JSON object
    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start != -1 and end > start:
        raw = raw[start:end]
    return json.loads(raw)


async def generate_hangout_plan(owner_name: str, friends: list[dict], schedule_context: dict) -> dict:
    system_prompt, user_prompt = _build_prompt(owner_name, friends, schedule_context)

    raw = await _call_claude(system_prompt, user_prompt)

    try:
        return _parse_json(raw)
    except (json.JSONDecodeError, ValueError):
        # One retry — ask for strictly JSON
        retry_prompt = user_prompt + "\n\nIMPORTANT: Your previous response was not valid JSON. Reply with ONLY the JSON object, nothing else."
        raw2 = await _call_claude(system_prompt, retry_prompt)
        return _parse_json(raw2)
