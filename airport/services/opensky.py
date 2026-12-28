from datetime import datetime, timezone

import requests
from django.conf import settings
from django.core.cache import cache

TOKEN_URL = (
    "https://auth.opensky-network.org/auth/realms/opensky-network"
    "/protocol/openid-connect/token"
)
STATES_URL = "https://opensky-network.org/api/states/all"
TIMEOUT = 10
POSITION_TTL = 60 * 2
TOKEN_TTL = 60 * 25


class OpenSkyError(Exception):
    """OpenSky is unavailable or returned an error."""


def _get_headers() -> dict[str, str]:
    if not (settings.OPENSKY_CLIENT_ID and settings.OPENSKY_CLIENT_SECRET):
        return {}

    token = cache.get("opensky_token")
    if token is None:
        response = requests.post(
            TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": settings.OPENSKY_CLIENT_ID,
                "client_secret": settings.OPENSKY_CLIENT_SECRET,
            },
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        token = response.json()["access_token"]
        cache.set("opensky_token", token, TOKEN_TTL)
    return {"Authorization": f"Bearer {token}"}


def _parse_state(state: list) -> dict:
    speed = state[9]
    return {
        "icao24": state[0],
        "callsign": (state[1] or "").strip(),
        "longitude": state[5],
        "latitude": state[6],
        "altitude_m": state[7],
        "on_ground": state[8],
        "speed_kmh": round(speed * 3.6) if speed is not None else None,
        "last_contact": datetime.fromtimestamp(state[4], tz=timezone.utc),
    }


def get_live_position(icao24: str) -> dict | None:
    """Return the aircraft position, or None if it is not visible now."""
    cache_key = f"opensky_position_{icao24}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached["position"]

    try:
        response = requests.get(
            STATES_URL,
            params={"icao24": icao24},
            headers=_get_headers(),
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        states = response.json().get("states") or []
    except (requests.RequestException, KeyError, ValueError) as error:
        raise OpenSkyError("OpenSky is unavailable") from error

    position = _parse_state(states[0]) if states else None
    cache.set(cache_key, {"position": position}, POSITION_TTL)
    return position
