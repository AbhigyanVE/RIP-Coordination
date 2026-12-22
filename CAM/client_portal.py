"""Reads requirements LIVE from the Client portal's integration API.

    GET {CLIENT_PORTAL_URL}/api/integration/requirements      header: X-API-Key: <key>

The CAM portal never stores requirements itself: every request asks the Client portal.
If the Client portal is briefly unreachable, the last successful answer is reused (and
reported by ``status()``); if there has never been a successful answer, ClientPortalError
is raised and the API answers 502.

Settings (environment variable first, then CAM/.env):
    CLIENT_PORTAL_URL       default http://localhost:8000
    CLIENT_PORTAL_API_KEY   must equal the Client portal's INTEGRATION_API_KEY.
                            If unset, INTEGRATION_API_KEY is read from ../client/.env
                            (both portals live in the same repo during the demo).
    CLIENT_PORTAL_TIMEOUT   seconds, default 5
"""

from __future__ import annotations

import json
import os
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

CAM_DIR = Path(__file__).resolve().parent
CLIENT_ENV_FILE = CAM_DIR.parent / "client" / ".env"
INTEGRATION_PATH = "/api/integration/requirements"

# Field names the rest of the CAM portal uses for a requirement.
FIELDS = ["req_id", "client_name", "title", "description", "primary_technology", "technology", "created_at",
          "user_id", "client_username", "client_email"]

IST = timezone(timedelta(hours=5, minutes=30), "Asia/Kolkata")


class ClientPortalError(Exception):
    """The Client portal could not be read and no earlier data is available."""


# --------------------------------------------------------------------------- settings

def _read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _setting(name: str, default: str = "") -> str:
    return os.environ.get(name) or _read_env_file(CAM_DIR / ".env").get(name) or default


BASE_URL = _setting("CLIENT_PORTAL_URL", "http://localhost:8000").rstrip("/")
API_KEY = (_setting("CLIENT_PORTAL_API_KEY")
           or _read_env_file(CLIENT_ENV_FILE).get("INTEGRATION_API_KEY", ""))
TIMEOUT = float(_setting("CLIENT_PORTAL_TIMEOUT", "5"))


# --------------------------------------------------------------------------- state

_lock = threading.Lock()
_cache: list[dict[str, str]] | None = None
_state: dict = {"last_synced_at": None, "last_error": None, "using_cached_data": False}


def _now() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")


# --------------------------------------------------------------------------- transport

def _http_get(url: str, headers: dict[str, str]) -> object:
    """GET a URL and decode JSON. Replaced in tests by a fake Client portal."""
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.load(resp)


def _describe(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code == 401:
            return ("Client portal rejected the API key (401). Set CLIENT_PORTAL_API_KEY to the "
                    "Client portal's INTEGRATION_API_KEY.")
        return f"Client portal answered HTTP {exc.code}"
    if isinstance(exc, urllib.error.URLError):
        return f"Client portal not reachable at {BASE_URL} ({exc.reason})"
    return f"Could not read requirements from the Client portal: {exc!r}"


def _normalise(payload: object) -> list[dict[str, str]]:
    if not isinstance(payload, list):
        raise ValueError("expected a JSON list of requirements")
    rows = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        row = {f: str(item.get(f) if item.get(f) is not None else "").strip() for f in FIELDS}
        if row["req_id"]:
            rows.append(row)
    return rows


# --------------------------------------------------------------------------- public

def fetch_requirements() -> list[dict[str, str]]:
    """All client requirements, fresh from the Client portal (oldest first, as it returns them)."""
    global _cache
    try:
        if not API_KEY:
            raise ClientPortalError(
                "No API key for the Client portal. Set CLIENT_PORTAL_API_KEY (CAM/.env or "
                "environment) to the Client portal's INTEGRATION_API_KEY.")
        payload = _http_get(BASE_URL + INTEGRATION_PATH,
                            {"X-API-Key": API_KEY, "Accept": "application/json"})
        rows = _normalise(payload)
    except Exception as exc:  # noqa: BLE001 - any failure falls back to the last good answer
        message = str(exc) if isinstance(exc, ClientPortalError) else _describe(exc)
        with _lock:
            _state["last_error"] = message
            if _cache is None:
                _state["using_cached_data"] = False
                raise ClientPortalError(message) from exc
            _state["using_cached_data"] = True
            print(f"[WARN] {message} - using requirements from {_state['last_synced_at']}",
                  flush=True)
            return [dict(r) for r in _cache]
    with _lock:
        _cache = rows
        _state.update(last_synced_at=_now(), last_error=None, using_cached_data=False)
    return [dict(r) for r in rows]


def status() -> dict:
    """Connection details for the CAM frontend banner (tries a fresh fetch first)."""
    try:
        count = len(fetch_requirements())
    except ClientPortalError:
        count = 0
    with _lock:
        return {
            "client_portal_url": BASE_URL,
            "connected": _state["last_error"] is None,
            "api_key_configured": bool(API_KEY),
            "using_cached_data": _state["using_cached_data"],
            "last_synced_at": _state["last_synced_at"],
            "last_error": _state["last_error"],
            "requirement_count": count,
        }


def reset() -> None:
    """Forget cached data (tests)."""
    global _cache
    with _lock:
        _cache = None
        _state.update(last_synced_at=None, last_error=None, using_cached_data=False)
