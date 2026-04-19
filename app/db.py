from supabase import create_client, Client
from app.config import settings

# Anon client — used for user-scoped operations (passes user JWT)
def get_anon_client() -> Client:
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)

# Service role client — bypasses RLS, used only for admin ops
def get_service_client() -> Client:
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)

# Singleton anon client (re-used across requests; token injected per-request)
_anon_client: Client | None = None

def get_client() -> Client:
    global _anon_client
    if _anon_client is None:
        _anon_client = get_anon_client()
    return _anon_client
