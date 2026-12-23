"""Optional Google Places API (New) integration.

Disabled by default unless ``GOOGLE_PLACES_API_KEY`` is configured. The key is
only used server-side. Billing applies to live Google Places requests.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger("gram-setu.google-places")

_SEARCH_TEXT_URL = "https://places.googleapis.com/v1/places:searchText"
_FIELD_MASK = ",".join(
    (
        "places.displayName",
        "places.location",
        "places.types",
        "places.formattedAddress",
        "places.businessStatus",
    )
)


def status() -> dict:
    configured = settings.google_places_configured
    return {
        "name": "Google Places API",
        "enabled": bool(settings.GOOGLE_PLACES_ENABLED),
        "configured": configured,
        "status": "configured" if configured else "not_configured",
        "detail": (
            "GOOGLE_PLACES_API_KEY is configured; live requests may incur billing."
            if configured
            else "Set GOOGLE_PLACES_API_KEY to enable live Places competitor data."
        ),
        "note": "Optional supplement to OpenStreetMap. Never exposed to the browser.",
    }


def _empty(status: str, message: str, **extra: Any) -> dict:
    base = {
        "status": status,
        "message": message,
        "source": "Google Places API",
        "live": status == "ok",
        "places": [],
    }
    base.update(extra)
    return base


def search_businesses(
    query: str,
    latitude: float,
    longitude: float,
    radius_km: float,
    max_results: int = 20,
) -> dict:
    """Text-search nearby businesses. Returns an explicit status on failure."""
    if not settings.GOOGLE_PLACES_ENABLED:
        return _empty("disabled", "Google Places is disabled on this server.")
    if not settings.GOOGLE_PLACES_API_KEY:
        return _empty(
            "not_configured",
            "Google Places API key is not configured. OpenStreetMap is used instead.",
        )

    payload = {
        "textQuery": query,
        "maxResultCount": max(1, min(int(max_results), 20)),
        "locationBias": {
            "circle": {
                "center": {"latitude": float(latitude), "longitude": float(longitude)},
                "radius": max(100.0, min(float(radius_km) * 1000.0, 50000.0)),
            }
        },
    }
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": settings.GOOGLE_PLACES_API_KEY,
        "X-Goog-FieldMask": _FIELD_MASK,
    }
    try:
        response = httpx.post(
            _SEARCH_TEXT_URL,
            json=payload,
            headers=headers,
            timeout=settings.GOOGLE_PLACES_TIMEOUT_SECONDS,
        )
        if response.status_code != 200:
            logger.warning(
                "Google Places request failed: HTTP %s %s",
                response.status_code,
                response.text[:200],
            )
            return _empty(
                "error",
                f"Google Places returned HTTP {response.status_code}. "
                "Check billing, API enablement and key restrictions.",
            )
        data = response.json()
        places: list[dict] = []
        for place in data.get("places", []) or []:
            location = place.get("location") or {}
            try:
                lat = float(location["latitude"])
                lon = float(location["longitude"])
            except (KeyError, TypeError, ValueError):
                continue
            display = place.get("displayName") or {}
            places.append(
                {
                    "name": (display.get("text") if isinstance(display, dict) else "") or "Unnamed business",
                    "latitude": lat,
                    "longitude": lon,
                    "types": place.get("types", []) or [],
                    "address": place.get("formattedAddress", ""),
                    "business_status": place.get("businessStatus", ""),
                    "source": "Google Places (live)",
                    "is_demo": False,
                }
            )
        return _empty(
            "ok",
            f"Google Places returned {len(places)} result(s).",
            places=places,
        )
    except Exception as exc:  # noqa: BLE001 - explicit status
        logger.warning("Google Places request error: %s: %s", type(exc).__name__, str(exc)[:300])
        return _empty(
            "unavailable",
            "Google Places could not be reached. OpenStreetMap is used instead.",
        )
