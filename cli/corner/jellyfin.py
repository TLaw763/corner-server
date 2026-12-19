"""A Jellyfin API key for corner and the hub (D-024, T-024).

`corner logins set jellyfin` asks once for a Jellyfin admin login, signs in,
creates an API key named "corner" (or reuses the one made before), signs out
again and keeps only the key, in the install's .env as
CORNER_CORE__JELLYFIN_API_KEY. The password is never stored. Setup steps
and the hub use the key; deleting it in Jellyfin's Dashboard (API Keys)
stops them, and `corner logins --check` says so.
"""
from pathlib import Path

from . import core_version
from .envfile import set_env
from .errors import CornerError
from .settings import env_name
from .site import read_env
from .setupkit import HttpError, request

KEY_NAME = "corner"
KEY_VAR = env_name("core", "jellyfin_api_key")


def _client_header(token=None):
    # Jellyfin wants to know which app is asking, even to sign in.
    header = f'MediaBrowser Client="corner", Device="corner", DeviceId="corner-cli", Version="{core_version()}"'
    return {"Authorization": header + (f', Token="{token}"' if token else "")}


def saved_key(data_dir):
    return read_env(Path(data_dir) / ".env").get(KEY_VAR) or None


def check_key(base, key, *, http=request):
    """True if Jellyfin takes the key, False if it refuses it. Raises CornerError if unreachable."""
    try:
        http("GET", f"{base}/System/Info", headers=_client_header(key))
        return True
    except HttpError as err:
        if err.status in (401, 403):
            return False
        raise CornerError(f"Jellyfin answered {err}") from None
    except OSError as err:
        raise CornerError(f"can't reach Jellyfin at {base} ({err}); is it running? (corner status)") from None


def make_key(base, user, password, *, http=request):
    """Sign in as an admin, get the "corner" API key (made once), sign out. Returns the key."""
    if not user or not password:
        raise CornerError("give both the Jellyfin username and password")
    try:
        auth = http("POST", f"{base}/Users/AuthenticateByName", {"Username": user, "Pw": password},
                    headers=_client_header())
    except HttpError as err:
        if err.status == 401:
            raise CornerError("Jellyfin says that username or password is wrong") from None
        raise CornerError(f"Jellyfin refused the sign-in ({err})") from None
    except OSError as err:
        raise CornerError(f"can't reach Jellyfin at {base} ({err}); is it running? (corner status)") from None
    token = (auth or {}).get("AccessToken")
    if not token:
        raise CornerError("Jellyfin's sign-in answer had no token")
    try:
        if not ((auth.get("User") or {}).get("Policy") or {}).get("IsAdministrator"):
            raise CornerError("that account isn't a Jellyfin admin; use an admin login (Dashboard → Users)")
        headers = _client_header(token)
        key = _find_key(http("GET", f"{base}/Auth/Keys", headers=headers))
        if key is None:
            http("POST", f"{base}/Auth/Keys?app={KEY_NAME}", headers=headers)
            key = _find_key(http("GET", f"{base}/Auth/Keys", headers=headers))
        if key is None:
            raise CornerError("Jellyfin made the API key but didn't list it; try again")
        return key
    except HttpError as err:
        raise CornerError(f"Jellyfin refused to make an API key ({err})") from None
    finally:
        try:
            http("POST", f"{base}/Sessions/Logout", headers=_client_header(token))
        except (HttpError, OSError):
            pass  # the sign-in session ends on its own; the key is what matters


def _find_key(listing):
    """The newest key named "corner" in Jellyfin's /Auth/Keys answer, or None."""
    items = [k for k in (listing or {}).get("Items", []) if k.get("AppName") == KEY_NAME and k.get("AccessToken")]
    items.sort(key=lambda k: k.get("DateCreated") or "")
    return items[-1]["AccessToken"] if items else None


def set_login(site, base, user, password, *, http=request):
    """Make (or reuse) corner's key with this admin login and save it. Returns the key."""
    key = make_key(base, user, password, http=http)
    set_env(site.data_dir / ".env", {KEY_VAR: key})
    return key
