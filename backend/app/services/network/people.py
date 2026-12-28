"""Where people live, how many each tower serves, and what that means for a shop."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from app.services.network import oskit, sources

NEAR_KM = 1.0  # walking distance used to compare tower areas
MIN_SETTLEMENTS = 3  # with fewer, one mapped village would attract everybody
SETTLED_SHARE = 0.7  # assumption: this share lives in mapped settlements

# Kind of place -> (typical people, spread in km). Only the relative size
# matters, and a population recorded on the map is used instead when present.
_PLACES = {
    "city": (50000, 2.5), "town": (15000, 1.0), "suburb": (5000, 0.7),
    "quarter": (1500, 0.4), "neighbourhood": (1500, 0.4), "village": (2000, 0.4), "hamlet": (300, 0.3),
}
_SHOP_AMENITIES = ("marketplace", "pharmacy", "restaurant", "cafe", "fast_food")

surroundings_cache = oskit.LRUCache(capacity=64, ttl_seconds=24 * 3600)


@dataclass
class Settlement:
    name: str
    lat: float
    lon: float
    size: float
    spread_km: float


@dataclass
class Surroundings:
    settlements: list[Settlement] = field(default_factory=list)
    shops: list[tuple[float, float]] = field(default_factory=list)
    available: bool = False
    problem: str = ""  # why there is no map data


@dataclass
class Point:
    lat: float
    lon: float
    people: float


def parse(elements: list[dict]) -> Surroundings:
    found = Surroundings(available=True)
    for el in elements:
        at, tags = el.get("center") or el, el.get("tags") or {}
        if at.get("lat") is None or at.get("lon") is None:
            continue
        lat, lon = float(at["lat"]), float(at["lon"])
        if tags.get("place") in _PLACES:
            size, spread = _PLACES[tags["place"]]
            digits = str(tags.get("population", "")).replace(",", "").strip()
            if digits.isdecimal() and int(digits) > 0:
                size = int(digits)
            found.settlements.append(Settlement(tags.get("name", ""), lat, lon, size, spread))
        elif tags.get("shop") or tags.get("amenity") in _SHOP_AMENITIES:
            found.shops.append((lat, lon))
    return found


def load_surroundings(lat: float, lon: float, radius_km: float, location_known: bool) -> Surroundings:
    """Settlements and shops from OpenStreetMap. Empty if it does not respond."""
    if not location_known:
        return Surroundings(problem="The village location is not known")
    key = (round(lat, 3), round(lon, 3), radius_km)
    cached = surroundings_cache.get(key)
    if cached is not None:
        return cached
    around = f"(around:{int((radius_km + NEAR_KM) * 1000)},{lat},{lon})"
    query = (
        "[out:json][timeout:12];("
        f'node["place"~"^({"|".join(_PLACES)})$"]{around};'
        f'nwr["shop"]{around};'
        f'nwr["amenity"~"^({"|".join(_SHOP_AMENITIES)})$"]{around};'
        ");out center tags 3000;"
    )
    try:
        found = parse(sources.overpass(query))
    except sources.SourceError as exc:
        return Surroundings(problem=str(exc))
    surroundings_cache.put(key, found)
    return found


def place_people(rows: list[list[tuple[float, float]]], population: float,
                 settlements: list[Settlement]) -> tuple[list[list[Point]], bool]:
    """Share the population over the sample points.

    Returns (rows of points, True if settlements shaped the result). Without
    enough settlements everyone is spread evenly.
    """
    count = sum(len(r) for r in rows)
    pull = [[sum(
        s.size / s.spread_km**2
        * math.exp(-sources.flat_km(lat, lon, s.lat, s.lon) ** 2 / (2 * s.spread_km**2))
        for s in settlements) for lat, lon in row] for row in rows]
    total = sum(map(sum, pull))
    shaped = len(settlements) >= MIN_SETTLEMENTS and total > 0
    even = population / count
    return [[
        Point(lat, lon, even * (1 - SETTLED_SHARE) + population * SETTLED_SHARE * w / total if shaped else even)
        for (lat, lon), w in zip(row, weights)
    ] for row, weights in zip(rows, pull)], shaped


def people_near(rows: list[list[Point]], lat: float, lon: float, area_per_point: float) -> float:
    """People living within NEAR_KM of a tower.

    A tower at the edge has part of its circle outside the search area. The
    part inside is scaled up, so that edge towers are compared fairly.
    """
    inside = [p.people for row in rows for p in row if sources.flat_km(lat, lon, p.lat, p.lon) <= NEAR_KM]
    if not inside:
        return 0.0
    return sum(inside) / (len(inside) * area_per_point) * math.pi * NEAR_KM**2


def shops_near(shops: list[tuple[float, float]], lat: float, lon: float) -> int:
    return sum(sources.flat_km(lat, lon, a, b) <= NEAR_KM for a, b in shops)


def potential(people: float, average: float) -> str:
    """Compare one tower area with the average for this search."""
    ratio = people / average if average else 0
    return "high" if ratio >= 1.25 else "medium" if ratio >= 0.75 else "low"
