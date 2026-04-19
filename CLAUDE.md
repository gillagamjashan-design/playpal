# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
make install          # Install Python dependencies
make dev              # Start FastAPI with hot reload on :8000
make supabase-start   # Start local Supabase (Docker required)
make supabase-stop    # Stop local Supabase
make migrate          # Apply all migrations to local Supabase
make logs             # Tail uvicorn log at /tmp/uvicorn.log
```

No test suite is configured. The app has no `pytest` setup.

## Architecture

**PlayPal** is a FastAPI web app that uses Google OAuth (via Supabase) for auth and an AI agent to suggest hangout times based on friends' schedules.

### Auth flow
- Google OAuth implicit flow: Supabase returns tokens in the URL hash fragment
- `auth_callback.html` reads the hash client-side and POSTs tokens to `/auth/session`
- Tokens are stored in a signed `itsdangerous` cookie (`playpal_session`)
- `dependencies.get_current_user()` decodes the JWT locally on every request — no Supabase network call
- `dependencies.get_db_client_for_user()` creates a Supabase client with the user JWT injected via `postgrest.auth()` so Supabase RLS applies automatically

### Database (Supabase / Postgres)
Four tables, all behind RLS (owner-only policies):
- `users` — mirrors `auth.users`; populated by `handle_new_user` trigger on signup
- `friends` — user's manually-entered friends (name + optional email)
- `schedules` — weekly recurring busy slots per `owner_id`; `friend_id=null` means the owner's own schedule, non-null means a friend's schedule entered by the owner
- `hangouts` — AI-generated hangout plans saved after generation

Migrations live in `supabase/migrations/`. Apply with `make migrate`.

### AI agent (`app/services/ai_agent.py`)
`generate_hangout_plan()` spawns `claude --print` as an async subprocess (not the Anthropic SDK). It:
1. Strips `CLAUDECODE`/`CLAUDE_CODE_SESSION`/`CLAUDE_CODE_ENTRYPOINT` env vars to avoid nested-session conflicts
2. Runs with `cwd=/tmp` to prevent CLAUDE.md discovery in the workspace
3. Parses JSON from the response (with one retry on parse failure)

The schedule context is built by `schedule_service.build_schedule_context()`, which computes free slots (6:00–23:00 window) from stored busy slots.

### Environment variables (`.env`)
```
SUPABASE_URL
SUPABASE_ANON_KEY
SUPABASE_SERVICE_ROLE_KEY
GOOGLE_CLIENT_ID
GOOGLE_CLIENT_SECRET
APP_BASE_URL          # e.g. http://localhost:8000
SESSION_SECRET_KEY
ANTHROPIC_API_KEY     # unused at runtime — Claude CLI handles auth
ANTHROPIC_BASE_URL    # optional proxy
```

### Templates & static files
- Jinja2 templates in `app/templates/`
- Static assets in `static/` (CSS in `static/css/`, JS in `static/js/`)
- Templates directory is set per-router: `Jinja2Templates(directory="app/templates")`
