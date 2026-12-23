"""Geospatial data access with graceful degradation.

Uses OpenStreetMap (Nominatim + Overpass) when the network is available and
falls back to clearly-labelled demonstration mode otherwise.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

import httpx

from app.core.config import settings

_OVERPASS_MIRRORS = [
    settings.OSM_OVERPASS_URL,
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]


def overpass_post(query: str, timeout: float = 12.0) -> dict | None:
    """POST a query, retrying across public Overpass mirrors. None on failure."""
    seen: set[str] = set()
    for url in _OVERPASS_MIRRORS:
        if not url or url in seen:
            continue
        seen.add(url)
        try:
            resp = httpx.post(
                url,
                data={"data": query},
                headers={
                    "User-Agent": "GramSetuAI/1.0 (rural-entrepreneurship-platform)",
                    "Accept": "application/json",
                },
                timeout=timeout,
            )
            if resp.status_code == 200:
                return resp.json()
        except Exception:  # noqa: BLE001 - try next mirror
            continue
    return None


OSM_TAG_MAP: dict[str, tuple[str, ...]] = {
    "grocery": ("shop=convenience", "shop=supermarket", "shop=greengrocer", "shop=general"),
    "dairy": ("shop=dairy", "amenity=dairy", "shop=milk"),
    "poultry": ("shop=butcher", "shop=poultry"),
    "fisheries": ("shop=seafood", "amenity=fishmonger"),
    "textile": ("shop=clothes", "shop=fabric", "shop=tailor"),
    "tailoring": ("shop=tailor", "craft=tailor"),
    "food_processing": ("craft=mill", "shop=bakery", "amenity=mill"),
    "manufacturing": ("craft=carpenter", "craft=metal_construction", "shop=doityourself"),
    "automobile": ("shop=car_repair", "shop=motorcycle_repair", "amenity=car_repair", "shop=car_parts"),
    "electronics_repair": ("shop=electronics", "craft=electronics_repair", "shop=appliance"),
    "mobile_computer": ("shop=mobile_phone", "shop=computer", "shop=electronics"),
    "transportation": ("amenity=transport", "office=logistics", "shop=car_rental"),
    "healthcare": ("amenity=pharmacy", "amenity=clinic", "amenity=doctors", "healthcare=pharmacy"),
    "beauty": ("shop=hairdresser", "shop=beauty", "leisure=beauty"),
    "agriculture": ("shop=agrarian", "shop=garden_centre", "amenity=farm"),
    "other": ("shop=yes", "amenity=marketplace"),
}


@dataclass
class Competitor:
    name: str
    category: str
    latitude: float
    longitude: float
    distance_km: float
    source: str
    is_demo: bool


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 2)


def geocode(query: str) -> tuple[float, float] | None:
    try:
        resp = httpx.get(
            f"{settings.OSM_NOMINATIM_URL}/search",
            params={"q": query, "format": "json", "limit": 1},
            headers={"User-Agent": "GramSetuAI/1.0 (rural-entrepreneurship-platform)"},
            timeout=8.0,
        )
        resp.raise_for_status()
        data = resp.json()
        if data:
            return float(data[0]["lat"]), float(data[0]["lon"])
    except Exception:  # noqa: BLE001 - network optional
        return None
    return None


def search_places(query: str, limit: int = 6) -> list[dict]:
    """Search place names via OpenStreetMap Nominatim (live when available)."""
    query = (query or "").strip()
    if len(query) < 2:
        return []
    try:
        resp = httpx.get(
            f"{settings.OSM_NOMINATIM_URL}/search",
            params={
                "q": query,
                "format": "jsonv2",
                "addressdetails": 1,
                "limit": max(1, min(limit, 10)),
                "countrycodes": "in",
            },
            headers={"User-Agent": "GramSetuAI/1.0 (rural-entrepreneurship-platform)"},
            timeout=8.0,
        )
        resp.raise_for_status()
        out: list[dict] = []
        for row in resp.json():
            try:
                lat = float(row["lat"])
                lon = float(row["lon"])
            except (KeyError, TypeError, ValueError):
                continue
            address = row.get("address", {}) or {}
            out.append(
                {
                    "name": row.get("name") or row.get("display_name", "").split(",")[0],
                    "display_name": row.get("display_name", ""),
                    "latitude": lat,
                    "longitude": lon,
                    "type": row.get("type", ""),
                    "state": address.get("state", ""),
                    "district": address.get("county") or address.get("state_district", ""),
                    "village": address.get("village") or address.get("town") or address.get("city", ""),
                }
            )
        return out
    except Exception:  # noqa: BLE001 - network optional
        return []


def _overpass_query(lat: float, lon: float, radius_km: float, category: str | None) -> str:
    radius_m = int(radius_km * 1000)
    tags = OSM_TAG_MAP.get(category or "other", OSM_TAG_MAP["other"])
    if category:
        tag_filters = list(tags)
    else:
        # union of all known tags for a broad competitor sweep
        tag_filters = [t for group in OSM_TAG_MAP.values() for t in group]
    parts = []
    seen = set()
    for tag in tag_filters:
        if tag in seen:
            continue
        seen.add(tag)
        k, v = tag.split("=", 1)
        parts.append(f'nwr["{k}"="{v}"](around:{radius_m},{lat},{lon});')
    return f"[out:json][timeout:20];({''.join(parts)});out center tags 120;"


def _classify(tags: dict) -> str:
    for key in ("shop", "amenity", "craft", "healthcare", "leisure", "office"):
        value = tags.get(key)
        if not value:
            continue
        for cat, mapped in OSM_TAG_MAP.items():
            for entry in mapped:
                k, v = entry.split("=", 1)
                if k == key and v == value:
                    return cat
    return "other"


def fetch_nearby_businesses(
    lat: float, lon: float, radius_km: float, category: str | None
) -> tuple[list[Competitor], str, bool]:
    """Return (competitors, source_label, is_live)."""
    query = _overpass_query(lat, lon, radius_km, category)
    data = overpass_post(query)
    if data is not None:
        elements = data.get("elements", [])
        out: list[Competitor] = []
        for el in elements:
            center = el.get("center") or {"lat": el.get("lat"), "lon": el.get("lon")}
            clat, clon = center.get("lat"), center.get("lon")
            if clat is None or clon is None:
                continue
            tags = el.get("tags", {})
            name = tags.get("name") or tags.get("operator") or "Unnamed business"
            out.append(
                Competitor(
                    name=name,
                    category=_classify(tags),
                    latitude=float(clat),
                    longitude=float(clon),
                    distance_km=haversine_km(lat, lon, float(clat), float(clon)),
                    source="OpenStreetMap",
                    is_demo=False,
                )
            )
        out.sort(key=lambda c: c.distance_km)
        out = [c for c in out if c.distance_km <= radius_km]
        return out, "OpenStreetMap (live query)", True
    return [], "OpenStreetMap unavailable — demonstration mode", False


def demo_competitors(
    lat: float, lon: float, radius_km: float, seed: int
) -> list[Competitor]:
    """Deterministic, clearly-labelled demonstration competitor set."""
    import random

    rng = random.Random(seed)
    template = [
        ("grocery", "Shree Ganesh Kirana Store"),
        ("grocery", "Gram Vikas General Store"),
        ("dairy", "Milk Collection Society"),
        ("tailoring", "Priya Tailoring Works"),
        ("automobile", "Shivaji Auto Service"),
        ("mobile_computer", "Digital Seva Kendra"),
        ("beauty", "Sneha Beauty Parlour"),
        ("agriculture", "Kisan Agri Inputs"),
        ("healthcare", "Jan Aushadhi Kendra"),
        ("poultry", "Local Poultry Seller"),
    ]
    count = rng.randint(6, 10)
    out: list[Competitor] = []
    chosen = rng.sample(template, min(count, len(template)))
    for cat, name in chosen:
        bearing = rng.uniform(0, 2 * math.pi)
        dist = rng.uniform(0.4, radius_km * 0.95)
        dlat = (dist / 111.0) * math.cos(bearing)
        dlon = (dist / (111.0 * max(0.2, math.cos(math.radians(lat))))) * math.sin(bearing)
        out.append(
            Competitor(
                name=name,
                category=cat,
                latitude=round(lat + dlat, 6),
                longitude=round(lon + dlon, 6),
                distance_km=round(dist, 2),
                source="Demonstration data (not a live census)",
                is_demo=True,
            )
        )
    out.sort(key=lambda c: c.distance_km)
    return out


def resolve_coordinates(state: str, district: str, block: str, village: str) -> tuple[float, float, str]:
    parts = [p for p in [village, block, district, state, "India"] if p]
    query = ", ".join(parts)
    coords = geocode(query)
    if coords:
        return coords[0], coords[1], "OpenStreetMap Nominatim (live geocode)"
    # Fallback: deterministic pseudo-coordinates around district centroid unknown;
    # use a stable offset so the demo map is usable, clearly labelled.
    seed = abs(hash(query)) % 10_000
    lat = 12.0 + (seed % 700) / 100.0
    lon = 75.0 + (seed % 500) / 100.0
    return round(lat, 4), round(lon, 4), "Demonstration coordinates (geocoder unavailable)"


def sleep_politeness() -> None:
    time.sleep(0.2)
