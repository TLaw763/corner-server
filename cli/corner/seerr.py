"""Seerr's owner account (D-029, T-025 B).

Seerr's first run needs a Jellyfin admin to sign in: that account becomes
Seerr's owner, and Seerr makes its own Jellyfin key with it. `corner logins
set seerr` asks once for a Jellyfin admin login, checks it is an admin in
Jellyfin, and signs in to Seerr with it, pointing Seerr at the install's
Jellyfin (`jellyfin:8096`). corner keeps no password: its Seerr API key is
the one corner made and hands Seerr at every start (CORNER_DOWNLOADS__SEERR_API_KEY).
The `seerr` setup step does the rest on the next `corner up`.
"""
from pathlib import Path

from . import jellyfin
from .errors import CornerError
from .settings import env_name
from .site import read_env
from .setupkit import HttpError, request

KEY_VAR = env_name("downloads", "seerr_api_key")


def saved_key(data_dir):
    return read_env(Path(data_dir) / ".env").get(KEY_VAR) or None


def has_owner(base, key, *, http=request):
    """True once Seerr has its owner account (its API key acts as the owner),
    False before. Raises CornerError if Seerr can't be reached."""
    try:
        http("GET", f"{base}/api/v1/settings/main", headers={"X-Api-Key": key})
        return True
    except HttpError as err:
        if err.status in (401, 403):
            return False
        raise CornerError(f"Seerr answered {err}") from None
    except OSError as err:
        raise CornerError(f"can't reach Seerr at {base} ({err}); is it running? (corner status)") from None


def check_admin(jf_base, user, password, *, http=request):
    """Sign in to Jellyfin, make sure the account is an admin, sign out."""
    if not user or not password:
        raise CornerError("give both the Jellyfin username and password")
    try:
        auth = http("POST", f"{jf_base}/Users/AuthenticateByName", {"Username": user, "Pw": password},
                    headers=jellyfin._client_header())
    except HttpError as err:
        if err.status == 401:
            raise CornerError("Jellyfin says that username or password is wrong") from None
        raise CornerError(f"Jellyfin refused the sign-in ({err})") from None
    except OSError as err:
        raise CornerError(f"can't reach Jellyfin at {jf_base} ({err}); is it running? (corner status)") from None
    token = (auth or {}).get("AccessToken")
    try:
        if not ((auth.get("User") or {}).get("Policy") or {}).get("IsAdministrator"):
            raise CornerError("that account isn't a Jellyfin admin; use an admin login (Dashboard → Users)")
    finally:
        if token:
            try:
                http("POST", f"{jf_base}/Sessions/Logout", headers=jellyfin._client_header(token))
            except (HttpError, OSError):
                pass


def set_owner(base, key, jf_base, user, password, *, http=request):
    """Make Seerr's owner account with this Jellyfin admin login. Returns
    False if Seerr already had one (nothing to do), True once made."""
    if has_owner(base, key, http=http):
        return False
    check_admin(jf_base, user, password, http=http)
    body = {"username": user, "password": password, "email": user,
            # Seerr reaches Jellyfin inside the install's network, by service name.
            "hostname": "jellyfin", "port": 8096, "useSsl": False, "urlBase": "", "serverType": 2}
    try:
        http("POST", f"{base}/api/v1/auth/jellyfin", body, timeout=60)
    except HttpError as err:
        raise CornerError(f"Seerr refused the sign-in ({err})") from None
    except OSError as err:
        raise CornerError(f"can't reach Seerr at {base} ({err}); is it running? (corner status)") from None
    if not has_owner(base, key, http=http):
        raise CornerError("Seerr made its owner account but doesn't take corner's key: run corner up "
                          "(it gives Seerr the key at start), then this again")
    return True
