"""Official Census of India / MoSPI population lookup with graceful fallback.

Queries the Office of the Registrar General & Census Commissioner's public
Data API (Census 2011) for the population, households and area of the block
(sub-district) or district requested by the user. When the API is disabled,
unreachable, or returns no matching area, callers fall back to a clearly
labelled demonstration estimate.

The API is open access and needs no key. Endpoint reference:
https://www.censusindia.gov.in/census.website/en/data/api/documentation
"""

from __future__ import annotations

import re
import time

import httpx

from app.core.config import settings

_CACHE_TTL_SECONDS = 6 * 60 * 60
_MISS_TTL_SECONDS = 10 * 60
_CACHE: dict[str, tuple[float, dict | None]] = {}


def _normalise(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _to_number(value) -> float | None:
    if value is None:
        return None
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _score(row: dict, want_state: str, want_district: str, want_block: str) -> float:
    level = row.get("level")
    if level not in ("district", "subdistrict"):
        return -1.0
    if not _to_number(row.get("population")) or not _to_number(row.get("area_km2")):
        return -1.0

    state_name = _normalise(row.get("state_name"))
    district_name = _normalise(row.get("district_name"))
    area_name = _normalise(row.get("areaname"))

    score = 0.0
    if want_state:
        if state_name == want_state:
            score += 100
        elif want_state in state_name or state_name in want_state:
            score += 60
        else:
            return -1.0

    if level == "subdistrict":
        if want_block:
            score += 10  # prefer the most local administrative unit
            if want_block and area_name == want_block:
                score += 50
            elif want_block and (want_block in area_name or area_name in want_block):
                score += 25
        else:
            score -= 5  # no block requested: prefer the district total
        if want_district and district_name == want_district:
            score += 40
        elif want_district and (want_district in district_name or district_name in want_district):
            score += 20
        elif want_district:
            score -= 30
    else:
        if not want_block:
            score += 5
        if want_district and area_name == want_district:
            score += 50
        elif want_district and (want_district in area_name or area_name in want_district):
            score += 25

    return score


def _search(term: str) -> list[dict]:
    term = term.strip()
    if len(term) < 2:
        return []
    try:
        resp = httpx.get(
            f"{settings.MOSPI_CENSUS_API_URL.rstrip('/')}/tables/geosearch/2011",
            params={"areaname": term.lower(), "limit": 30},
            headers={"User-Agent": "GramSetuAI/1.0 (rural-entrepreneurship-platform)"},
            timeout=settings.MOSPI_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        data = resp.json().get("data", [])
        return data if isinstance(data, list) else []
    except Exception:  # noqa: BLE001 - network optional, fall back to demo
        return []


def _candidate_terms(state: str, district: str, block: str, village: str) -> list[str]:
    terms: list[str] = []
    for value in (block, village, district):
        value = (value or "").strip()
        if value and value not in terms:
            terms.append(value)
        first = value.split()[0] if value else ""
        if first and first not in terms:
            terms.append(first)
    return terms[:4]


def lookup_area(state: str, district: str, block: str = "", village: str = "") -> dict | None:
    """Return official Census 2011 figures for the most local matching area.

    Prefers a matching sub-district/block within the requested district, then
    the district itself. Returns ``None`` when no verified area matches.
    """
    if not settings.mospi_census_enabled:
        return None

    want_state = _normalise(state)
    want_district = _normalise(district)
    want_block = _normalise(block)

    cache_key = f"{want_state}|{want_district}|{want_block}"
    cached = _CACHE.get(cache_key)
    if cached and cached[0] > time.monotonic():
        return cached[1]

    best: dict | None = None
    best_score = 0.0
    for term in _candidate_terms(state, district, block, village):
        for row in _search(term):
            score = _score(row, want_state, want_district, want_block)
            if score > best_score:
                population = _to_number(row.get("population"))
                area = _to_number(row.get("area_km2"))
                households = _to_number(row.get("nb_hh"))
                if not population or not area:
                    continue
                best_score = score
                best = {
                    "level": row.get("level"),
                    "area_name": row.get("areaname") or "",
                    "state": row.get("state_name") or "",
                    "district": row.get("district_name") or "",
                    "subdistrict": row.get("subdistrict_name") or "",
                    "population": int(population),
                    "households": int(households) if households else None,
                    "area_sqkm": round(area, 2),
                    "density_per_sqkm": round(population / area, 1),
                }

    _CACHE[cache_key] = (
        time.monotonic() + (_CACHE_TTL_SECONDS if best else _MISS_TTL_SECONDS),
        best,
    )
    return best
