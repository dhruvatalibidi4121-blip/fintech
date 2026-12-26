"""Find a village on the map."""

from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass

import httpx

from app.core.config import settings
from app.services.network import oskit, sources

# The population comes from the 2011 Census, which uses the names of that time.
_NAMES_IN_2011 = {
    "bengaluru urban": "Bangalore", "bengaluru": "Bangalore", "mysuru": "Mysore", "mangaluru": "Mangalore",
    "belagavi": "Belgaum", "kalaburagi": "Gulbarga", "shivamogga": "Shimoga", "tumakuru": "Tumkur",
    "vijayapura": "Bijapur", "ballari": "Bellary", "chikkamagaluru": "Chikmagalur", "hubballi": "Hubli",
    "hosapete": "Hospet", "gurugram": "Gurgaon", "prayagraj": "Allahabad", "ayodhya": "Faizabad",
}
_RENAMED = re.compile(r"\b(" + "|".join(_NAMES_IN_2011) + r")\b", re.IGNORECASE)

PAUSE_SECONDS = 1.1  # Nominatim allows one search a second

place_cache = oskit.LRUCache(capacity=128, ttl_seconds=24 * 3600)


@dataclass(frozen=True)
class Place:
    lat: float
    lon: float
    known: bool
    source: str
    problem: str = ""  # shown to the user when this is not the village itself


def census_name(name: str) -> str:
    """Turn a renamed place into its 2011 name: "Bengaluru North" -> "Bangalore North"."""
    return _RENAMED.sub(lambda m: _NAMES_IN_2011[m.group(1).lower()], name)


def _search(query: str) -> tuple[float, float] | None:
    resp = httpx.get(f"{settings.OSM_NOMINATIM_URL}/search",
                     params={"q": query, "format": "json", "limit": 1, "countrycodes": "in"},
                     headers=sources.USER_AGENT, timeout=8.0)
    resp.raise_for_status()
    found = resp.json()
    return (float(found[0]["lat"]), float(found[0]["lon"])) if found else None


def locate(state: str, district: str, block: str, village: str) -> Place:
    """Search with the taluk, then without it, then for the taluk itself.

    The map often lists a village without its taluk, and one word that does not
    match is enough for a search to find nothing.
    """
    key = tuple(part.strip().lower() for part in (state, district, block, village))
    cached = place_cache.get(key)
    if cached is not None:
        return cached

    searches = [(village, block, district, state), (village, district, state)]
    if block.strip() and key[2] != key[3]:
        searches.append((block, district, state))
    queries = list(dict.fromkeys(", ".join(p.strip() for p in (*parts, "India") if p.strip()) for parts in searches))
    problem = f"{village} was not found on the map"
    for number, query in enumerate(queries):
        if number:
            time.sleep(PAUSE_SECONDS)
        try:
            at = _search(query)
        except Exception as exc:  # noqa: BLE001 - network optional
            sources.log.warning("Village search failed: %s", type(exc).__name__)
            problem = "The map search did not respond"
            break
        if at:
            is_taluk = len(searches) == 3 and query == queries[-1]
            place = Place(*at, True, "OpenStreetMap Nominatim",
                          f"{village} was not found on the map, so this shows {block.strip()} instead" if is_taluk else "")
            place_cache.put(key, place)
            return place
    # A steady made-up spot, so that the demo looks the same every time.
    seed = int(hashlib.sha256("|".join(key).encode()).hexdigest(), 16)
    return Place(12 + seed % 700 / 100, 75 + seed // 700 % 300 / 100, False,
                 "Made-up location for the demo", f"{problem}, so this map shows a made-up location")
