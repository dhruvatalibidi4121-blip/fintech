"""Mobile search & local demand intelligence.

Aggregates four honest signals:

* de-identified platform search events (internal, aggregate only)
* voluntary structured local surveys (consent required, no PII)
* OpenStreetMap competitor locations (live)
* Google Trends relative interest (live, relative 0-100 only)

Google Places and Google Earth Engine are optional supplements. Nothing here
fabricates search volumes, population or competitor data: every integration
reports an explicit status and the opportunity score is labelled as modelled.
"""

from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta, timezone
from statistics import mean
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import LocalCustomerSurvey, LocalDemandAnalysis, LocalSearchEvent, User
from app.services import gee_service, geo, google_trends, places_service
from app.services.demand_taxonomy import (
    DEMAND_CATEGORIES,
    TAG_TO_CATEGORY,
    all_osm_tags,
    category_by_slug,
    validate_category,
)

logger = logging.getLogger("gram-setu.demand")

_DEMAND_LEVEL_VALUE = {"low": 1.0, "medium": 2.0, "high": 3.0}
_ALLOWED_RADII = (2.0, 5.0, 10.0)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _since() -> datetime:
    return _now() - timedelta(days=max(1, int(settings.DEMAND_TREND_MONTHS)) * 31)


def _clean(value: str | None) -> str:
    return (value or "").strip()


def _location_label(payload: dict) -> str:
    parts = [
        _clean(payload.get("village")),
        _clean(payload.get("taluk")),
        _clean(payload.get("district")),
        _clean(payload.get("state")),
    ]
    return ", ".join(part for part in parts if part) or "Selected location"


def _event_location_filters(model, payload: dict) -> list:
    filters = []
    for field in ("state", "district", "taluk", "village"):
        value = _clean(payload.get(field))
        if value:
            filters.append(func.lower(getattr(model, field)) == value.lower())
    return filters


def _count_map(rows) -> dict[str, int]:
    return {str(row[0]): int(row[1]) for row in rows if row[0]}


def _share(count: int | None, total: int | None) -> float | None:
    if count is None or not total:
        return None
    return round(count / total * 100, 1)


def _aggregate_searches(
    db: Session, payload: dict, min_group: int
) -> tuple[dict, dict]:
    since = _since()
    global_rows = db.execute(
        select(LocalSearchEvent.category, func.count())
        .where(LocalSearchEvent.created_at >= since)
        .group_by(LocalSearchEvent.category)
    ).all()
    global_counts = _count_map(global_rows)
    global_total = sum(global_counts.values())

    local_stmt = select(LocalSearchEvent.category, func.count()).where(
        LocalSearchEvent.created_at >= since
    )
    local_filters = _event_location_filters(LocalSearchEvent, payload)
    if local_filters:
        local_stmt = local_stmt.where(*local_filters)
    local_rows = db.execute(local_stmt.group_by(LocalSearchEvent.category)).all()
    raw_local = _count_map(local_rows)
    local_total = sum(raw_local.values())
    local_available = local_total >= min_group
    if not local_available:
        local_total_out = None
        local_counts: dict[str, int | None] = {}
    else:
        local_total_out = local_total
        local_counts = {
            slug: (count if count >= min_group else None)
            for slug, count in raw_local.items()
        }

    categories = []
    for category in DEMAND_CATEGORIES:
        slug = category["slug"]
        count = local_counts.get(slug)
        categories.append(
            {
                "slug": slug,
                "label": category["label"],
                "global_count": global_counts.get(slug, 0),
                "local_count": count,
                "local_share_pct": _share(count, local_total_out),
            }
        )
    categories.sort(
        key=lambda row: (
            row["local_count"] if row["local_count"] is not None else -1,
            row["global_count"],
        ),
        reverse=True,
    )
    summary = {
        "global_total": global_total,
        "local_total": local_total_out,
        "local_available": local_available,
        "local_suppressed": not local_available,
        "min_group_size": min_group,
        "window_days": max(1, int(settings.DEMAND_TREND_MONTHS)) * 31,
        "categories": categories,
    }
    return summary, raw_local


def _aggregate_surveys(
    db: Session, payload: dict, min_group: int
) -> tuple[dict, dict, dict]:
    since = _since()
    stmt = select(
        LocalCustomerSurvey.category,
        LocalCustomerSurvey.demand_level,
        func.count(),
    ).where(
        LocalCustomerSurvey.created_at >= since,
        LocalCustomerSurvey.consent == True,  # noqa: E712
    )
    filters = _event_location_filters(LocalCustomerSurvey, payload)
    if filters:
        stmt = stmt.where(*filters)
    rows = db.execute(
        stmt.group_by(LocalCustomerSurvey.category, LocalCustomerSurvey.demand_level)
    ).all()

    counts: dict[str, int] = {}
    level_totals = {"low": 0, "medium": 0, "high": 0}
    level_weighted = 0.0
    for category, level, count in rows:
        cat = str(category)
        value = int(count)
        counts[cat] = counts.get(cat, 0) + value
        if level in level_totals:
            level_totals[str(level)] += value
        level_weighted += _DEMAND_LEVEL_VALUE.get(str(level), 2.0) * value

    total = sum(counts.values())
    available = total >= min_group
    if available:
        category_counts: dict[str, int | None] = {
            slug: (count if count >= min_group else None)
            for slug, count in counts.items()
        }
        total_out = total
        avg_index = (
            round((level_weighted / total - 1.0) / 2.0 * 100, 1) if total else None
        )
    else:
        category_counts = {}
        total_out = None
        avg_index = None

    categories = [
        {
            "slug": category["slug"],
            "label": category["label"],
            "count": category_counts.get(category["slug"]),
            "share_pct": _share(category_counts.get(category["slug"]), total_out),
        }
        for category in DEMAND_CATEGORIES
    ]
    categories.sort(
        key=lambda row: row["count"] if row["count"] is not None else -1,
        reverse=True,
    )
    summary = {
        "local_total": total_out,
        "local_available": available,
        "local_suppressed": not available,
        "min_group_size": min_group,
        "demand_distribution": level_totals if available else {},
        "average_demand_index": avg_index,
        "categories": categories,
    }
    return summary, counts, level_totals


def _resolve_coordinates(payload: dict) -> tuple[float, float, str]:
    lat = payload.get("latitude")
    lon = payload.get("longitude")
    if lat is not None and lon is not None:
        return float(lat), float(lon), "Coordinates provided by user"
    query = _location_label(payload)
    coords = geo.geocode(query)
    if not coords:
        raise ValueError(
            "Could not locate this place. Provide village/taluk/district/state or "
            "supply latitude and longitude."
        )
    return coords[0], coords[1], "OpenStreetMap Nominatim (live geocode)"


def _osm_query(lat: float, lon: float, radius_km: float, tags: list[str]) -> str:
    radius_m = int(max(1.0, float(radius_km)) * 1000)
    parts: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        if tag in seen or "=" not in tag:
            continue
        seen.add(tag)
        key, value = tag.split("=", 1)
        parts.append(f'nwr["{key}"="{value}"](around:{radius_m},{lat},{lon});')
    return (
        f"[out:json][timeout:25];({''.join(parts)});"
        f"out center tags {max(1, int(settings.DEMAND_MAX_COMPETITORS))};"
    )


def _classify_tags(tags: dict, fallback: str | None) -> str | None:
    for key in ("shop", "amenity", "craft", "healthcare", "office"):
        value = tags.get(key)
        if not value:
            continue
        slug = TAG_TO_CATEGORY.get(f"{key}={value}")
        if slug:
            return slug
    return fallback


def _fetch_osm_competitors(
    lat: float, lon: float, radius_km: float, category_slug: str | None
) -> dict:
    category = category_by_slug(category_slug)
    tags = list(category["osm_tags"]) if category else all_osm_tags()
    query = _osm_query(lat, lon, radius_km, tags)
    data = geo.overpass_post(query, timeout=25.0)
    if data is None:
        return {
            "status": "unavailable",
            "message": "OpenStreetMap Overpass is unavailable right now.",
            "source": "OpenStreetMap",
            "live": False,
            "businesses": [],
        }
    businesses: list[dict] = []
    seen: set[tuple] = set()
    for element in data.get("elements", []) or []:
        center = element.get("center") or {
            "lat": element.get("lat"),
            "lon": element.get("lon"),
        }
        try:
            blat = float(center["lat"])
            blon = float(center["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        distance = geo.haversine_km(lat, lon, blat, blon)
        if distance > radius_km:
            continue
        tags = element.get("tags", {}) or {}
        name = (
            tags.get("name")
            or tags.get("operator")
            or tags.get("brand")
            or "Unnamed business"
        )
        key = (str(name).lower().strip(), round(blat, 4), round(blon, 4))
        if key in seen:
            continue
        seen.add(key)
        businesses.append(
            {
                "name": str(name),
                "category": _classify_tags(tags, category_slug),
                "latitude": round(blat, 6),
                "longitude": round(blon, 6),
                "distance_km": round(distance, 2),
                "source": "OpenStreetMap (live)",
                "is_demo": False,
            }
        )
    businesses.sort(key=lambda row: row["distance_km"])
    businesses = businesses[: int(settings.DEMAND_MAX_COMPETITORS)]
    return {
        "status": "ok",
        "message": f"OpenStreetMap returned {len(businesses)} business location(s).",
        "source": "OpenStreetMap Overpass API (live)",
        "live": True,
        "businesses": businesses,
    }


def _merge_places(
    businesses: list[dict],
    places: dict,
    category_slug: str | None,
) -> list[dict]:
    if not category_slug or places.get("status") != "ok":
        return businesses
    seen = {
        (row["name"].lower().strip(), round(row["latitude"], 4), round(row["longitude"], 4))
        for row in businesses
    }
    merged = list(businesses)
    for place in places.get("places", []) or []:
        key = (
            str(place.get("name", "")).lower().strip(),
            round(float(place.get("latitude", 0)), 4),
            round(float(place.get("longitude", 0)), 4),
        )
        if key in seen:
            continue
        seen.add(key)
        merged.append(
            {
                "name": place.get("name") or "Unnamed business",
                "category": category_slug,
                "latitude": place.get("latitude"),
                "longitude": place.get("longitude"),
                "distance_km": None,
                "source": "Google Places (live)",
                "is_demo": False,
            }
        )
    return merged


def _competitor_geojson(businesses: list[dict]) -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [row["longitude"], row["latitude"]],
                },
                "properties": {
                    "name": row["name"],
                    "category": row.get("category"),
                    "distance_km": row.get("distance_km"),
                    "source": row.get("source"),
                    "is_demo": False,
                },
            }
            for row in businesses
            if row.get("latitude") is not None and row.get("longitude") is not None
        ],
    }


def _modeled_heatmap(
    lat: float,
    lon: float,
    radius_km: float,
    businesses: list[dict],
    demand_score: float | None,
    competitors_available: bool,
) -> dict:
    if demand_score is None:
        return {
            "type": "FeatureCollection",
            "features": [],
            "note": "No demand signal yet; modelled heatmap hidden until data exists.",
        }
    steps = 7
    span = radius_km / 111.0
    lat_step = (2 * span) / (steps - 1)
    lon_step = (2 * span) / (steps - 1) / max(0.2, math.cos(math.radians(lat)))
    features: list[dict] = []
    for i in range(steps):
        for j in range(steps):
            plat = lat - span + i * lat_step
            plon = lon - span + j * lon_step
            distance = geo.haversine_km(lat, lon, plat, plon)
            if distance > radius_km:
                continue
            nearby = None
            competition_factor = 50.0
            if competitors_available:
                nearby = sum(
                    1
                    for row in businesses
                    if row.get("latitude") is not None
                    and geo.haversine_km(
                        plat, plon, float(row["latitude"]), float(row["longitude"])
                    )
                    <= max(1.0, radius_km / 5)
                )
                competition_factor = 100.0 - min(100.0, nearby * 20.0)
            centrality = max(0.0, 1 - distance / max(radius_km, 0.001))
            score = (
                0.6 * demand_score
                + 0.25 * competition_factor
                + 0.15 * centrality * 100.0
            )
            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [round(plon, 6), round(plat, 6)],
                    },
                    "properties": {
                        "opportunity_score": round(max(0.0, min(100.0, score)), 1),
                        "nearby_competitors": nearby,
                        "competitor_data": (
                            "live" if competitors_available else "unavailable"
                        ),
                        "distance_km": round(distance, 2),
                        "modeled": True,
                        "basis": (
                            "Modelled from relative demand, competitor proximity and "
                            "centrality; not observed transactions."
                        ),
                    },
                }
            )
    return {
        "type": "FeatureCollection",
        "features": features,
        "note": (
            "Modelled opportunity grid. It does not claim measured local demand "
            "or population at each point."
        ),
    }


def _alternative_points(
    heatmap: dict, center_lat: float, center_lon: float, radius_km: float, limit: int = 3
) -> list[dict]:
    """Pick separated high-opportunity modelled points from the heatmap.

    These are candidate micro-locations to validate on the ground, not claims
    that demand or population was measured at each point.
    """
    features = heatmap.get("features", []) if heatmap else []
    ranked = sorted(
        features,
        key=lambda feature: feature.get("properties", {}).get("opportunity_score", 0),
        reverse=True,
    )
    chosen: list[dict] = []
    minimum_gap = max(0.4, radius_km / 4.0)
    for feature in ranked:
        lon, lat = feature["geometry"]["coordinates"]
        if geo.haversine_km(center_lat, center_lon, lat, lon) < 0.25:
            continue
        if any(geo.haversine_km(item["latitude"], item["longitude"], lat, lon) < minimum_gap for item in chosen):
            continue
        properties = feature.get("properties", {})
        chosen.append(
            {
                "latitude": round(lat, 6),
                "longitude": round(lon, 6),
                "opportunity_score": properties.get("opportunity_score"),
                "nearby_competitors": properties.get("nearby_competitors"),
                "competitor_data": properties.get("competitor_data"),
                "distance_from_center_km": geo.haversine_km(center_lat, center_lon, lat, lon),
                "label": f"{geo.haversine_km(center_lat, center_lon, lat, lon)} km from centre",
                "note": (
                    "Modelled candidate micro-location. Validate footfall, access and "
                    "local customer demand on the ground."
                ),
            }
        )
        if len(chosen) >= limit:
            break
    return chosen


def _population_summary(lat: float, lon: float, radius_km: float) -> dict:
    try:
        result = gee_service.population_status_response(lat, lon, radius_km)
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.warning("GEE population lookup failed: %s: %s", type(exc).__name__, str(exc)[:300])
        return {
            "status": "error",
            "message": "Google Earth Engine population lookup failed.",
            "population": None,
            "population_density_per_sq_km": None,
            "area_sq_km": None,
            "dataset": None,
        }
    return {
        "status": result.get("status"),
        "message": result.get("message"),
        "population": result.get("population"),
        "population_density_per_sq_km": result.get("population_density_per_sq_km"),
        "area_sq_km": result.get("area_sq_km"),
        "dataset": result.get("dataset"),
        "analysis": result.get("analysis"),
    }


def _category_confidence(
    local_count: int | None,
    survey_count: int | None,
    trend_ok: bool,
    population_ok: bool,
) -> str:
    local_value = local_count or 0
    survey_value = survey_count or 0
    if local_value >= 30 and survey_value >= 10 and population_ok:
        return "high"
    if local_value >= 10 or (local_value >= 5 and survey_value >= 5):
        return "medium"
    if trend_ok or local_value >= 5 or survey_value >= 5:
        return "low"
    return "very_low"


def _category_signals(
    category: dict,
    local_searches: dict,
    raw_local_counts: dict,
    surveys: dict,
    survey_counts: dict,
    trend: dict,
    selected_slug: str | None,
    population: dict,
    competitor_counts: dict[str, int],
    total_competitors: int | None,
    min_group: int,
) -> dict:
    slug = category["slug"]
    local_count = None
    if local_searches.get("local_available"):
        count = raw_local_counts.get(slug, 0)
        if count >= min_group:
            local_count = count
    survey_count = None
    if surveys.get("local_available"):
        count = survey_counts.get(slug, 0)
        if count >= min_group:
            survey_count = count

    max_local = max(
        (value for value in raw_local_counts.values() if value >= min_group), default=0
    )
    max_survey = max(
        (value for value in survey_counts.values() if value >= min_group), default=0
    )
    search_index = (
        round(local_count / max_local * 100, 1)
        if local_count is not None and max_local
        else None
    )
    survey_index = (
        round(survey_count / max_survey * 100, 1)
        if survey_count is not None and max_survey
        else None
    )
    trend_index = None
    trend_direction = None
    if selected_slug == slug and trend.get("status") == "ok":
        monthly = [
            float(row["interest"])
            for row in trend.get("monthly_relative_interest", [])
        ]
        if monthly:
            trend_index = round(mean(monthly), 1)
        trend_direction = trend.get("direction")

    signals: list[tuple[str, float, float]] = []
    if search_index is not None:
        signals.append(("platform_searches", 0.45, search_index))
    if survey_index is not None:
        signals.append(("surveys", 0.3, survey_index))
    if trend_index is not None:
        signals.append(("google_trends", 0.25, trend_index))

    demand_score = None
    if signals:
        total_weight = sum(weight for _, weight, _ in signals)
        demand_score = round(
            sum(value * weight for _, weight, value in signals) / total_weight, 1
        )

    population_value = population.get("population")
    population_signal = None
    if population_value:
        population_signal = round(min(100.0, float(population_value) / 25000.0 * 100), 1)

    competitor_count = competitor_counts.get(slug)
    competitor_pressure = None
    if competitor_count is not None:
        if population_value:
            per_thousand = competitor_count / max(float(population_value) / 1000.0, 1.0)
            competitor_pressure = round(min(100.0, per_thousand * 25.0), 1)
        else:
            competitor_pressure = round(min(100.0, competitor_count * 10.0), 1)

    opportunity_score = None
    if demand_score is not None:
        if competitor_pressure is None:
            opportunity_score = round(
                0.8 * demand_score
                + 0.2 * (population_signal if population_signal is not None else 50.0),
                1,
            )
        elif population_signal is None:
            opportunity_score = round(
                0.75 * demand_score + 0.25 * (100.0 - competitor_pressure), 1
            )
        else:
            opportunity_score = round(
                0.6 * demand_score
                + 0.2 * population_signal
                + 0.2 * (100.0 - competitor_pressure),
                1,
            )
        opportunity_score = max(0.0, min(100.0, opportunity_score))

    if opportunity_score is None:
        opportunity_level = None
        data_status = "insufficient_data"
    else:
        opportunity_level = (
            "high" if opportunity_score >= 65 else "medium" if opportunity_score >= 45 else "low"
        )
        if signal_count := len(signals):
            data_status = "ok" if signal_count >= 2 else "partial"
        else:  # pragma: no cover - guarded above
            data_status = "insufficient_data"

    reasons: list[str] = []
    if search_index is not None and search_index >= 70:
        reasons.append("High relative platform search interest in this catchment.")
    if survey_index is not None and survey_index >= 70:
        reasons.append("Local survey demand is high versus other categories.")
    if trend_index is not None and trend_index >= 50:
        reasons.append("Google Trends relative interest is elevated for this keyword.")
    if competitor_pressure is not None and competitor_pressure <= 30:
        reasons.append("Competitor density looks low for the available population.")
    if competitor_pressure is not None and competitor_pressure >= 70:
        reasons.append("Competitor density looks high; differentiation will matter.")
    if population.get("status") == "ok" and population_value:
        reasons.append("Population estimate from Google Earth Engine is available.")
    if data_status == "insufficient_data":
        reasons.append(
            "Not enough local search/survey/trend signal to score this category yet."
        )
    if not reasons:
        reasons.append("Opportunity score is modelled from available relative signals.")

    if opportunity_level == "high":
        action = "Shortlist this category; validate with 5-10 local customer conversations."
    elif opportunity_level == "medium":
        action = "Watch this category and collect more local demand evidence."
    elif opportunity_level == "low":
        action = "Weak current signal; consider a different category or location."
    else:
        action = "Collect local search/survey evidence before deciding."

    return {
        "slug": slug,
        "label": category["label"],
        "local_search_count": local_count,
        "local_search_share_pct": _share(local_count, local_searches.get("local_total")),
        "global_search_count": next(
            (
                row["global_count"]
                for row in local_searches.get("categories", [])
                if row["slug"] == slug
            ),
            0,
        ),
        "survey_count": survey_count,
        "survey_share_pct": _share(survey_count, surveys.get("local_total")),
        "trend_relative_interest": trend_index,
        "trend_direction": trend_direction,
        "competitor_count": competitor_count,
        "total_competitors_fetched": total_competitors,
        "competitor_pressure": competitor_pressure,
        "demand_score": demand_score,
        "opportunity_score": opportunity_score,
        "opportunity_level": opportunity_level,
        "confidence": _category_confidence(
            local_count, survey_count, trend.get("status") == "ok", population.get("status") == "ok"
        ),
        "data_status": data_status,
        "reasons": reasons,
        "recommended_action": action,
    }


def _integration_statuses(
    local_searches: dict,
    surveys: dict,
    osm: dict,
    places: dict,
    trend: dict,
    population: dict,
) -> list[dict]:
    return [
        {
            "name": "Internal platform search analytics",
            "status": "ok" if local_searches.get("local_available") else "insufficient_data",
            "detail": (
                f"{local_searches.get('local_total')} local de-identified searches"
                if local_searches.get("local_available")
                else "Below privacy threshold or no local searches yet."
            ),
        },
        {
            "name": "Voluntary local surveys",
            "status": "ok" if surveys.get("local_available") else "insufficient_data",
            "detail": (
                f"{surveys.get('local_total')} local survey responses"
                if surveys.get("local_available")
                else "Below privacy threshold or no local surveys yet."
            ),
        },
        {
            "name": "OpenStreetMap competitors",
            "status": osm.get("status"),
            "detail": osm.get("message"),
        },
        {
            "name": "Google Trends",
            "status": trend.get("status"),
            "detail": trend.get("message")
            or "Select a category to load relative regional interest.",
        },
        {
            "name": "Google Places",
            "status": places.get("status"),
            "detail": places.get("message"),
        },
        {
            "name": "Google Earth Engine population",
            "status": population.get("status"),
            "detail": population.get("message"),
        },
    ]


def _build_analysis(
    db: Session, payload: dict, user: User
) -> dict:
    category_slug = _clean(payload.get("category")).lower() or None
    category = validate_category(category_slug) if category_slug else None
    if not payload.get("consent"):
        raise ValueError("Consent is required to analyse a location.")
    radius = float(payload.get("radius_km", 5.0))
    if radius not in _ALLOWED_RADII:
        raise ValueError("radius_km must be one of 2, 5 or 10")

    lat, lon, coordinate_source = _resolve_coordinates(payload)
    min_group = max(2, int(settings.DEMAND_MIN_GROUP_SIZE))

    local_searches, raw_local_counts = _aggregate_searches(db, payload, min_group)
    surveys, survey_counts, _ = _aggregate_surveys(db, payload, min_group)

    osm = _fetch_osm_competitors(lat, lon, radius, category_slug)
    businesses = list(osm.get("businesses", []))

    if category_slug:
        places = places_service.search_businesses(
            category["places_query"], lat, lon, radius, max_results=20
        )
        if places.get("status") == "ok":
            businesses = _merge_places(businesses, places, category_slug)
    else:
        places = {
            "status": "not_queried",
            "message": "Select a category to query Google Places (limits billing).",
            "places": [],
        }

    # Recompute distances/sorting after merging and trim to the cap.
    for row in businesses:
        if row.get("distance_km") is None and row.get("latitude") is not None:
            row["distance_km"] = round(
                geo.haversine_km(lat, lon, float(row["latitude"]), float(row["longitude"])),
                2,
            )
    businesses = [
        row
        for row in businesses
        if row.get("distance_km") is not None and row["distance_km"] <= radius
    ]
    businesses.sort(key=lambda row: row.get("distance_km") or 9999)
    businesses = businesses[: int(settings.DEMAND_MAX_COMPETITORS)]

    competitors_available = osm.get("status") == "ok" or places.get("status") == "ok"
    if competitors_available:
        competitor_counts: dict[str, int] = {
            category["slug"]: 0 for category in DEMAND_CATEGORIES
        }
        for row in businesses:
            slug = row.get("category")
            if slug in competitor_counts:
                competitor_counts[slug] += 1
    else:
        competitor_counts = {}
    total_competitors = len(businesses) if competitors_available else None

    trend = (
        google_trends.fetch_category_trends(
            category_slug,
            state=_clean(payload.get("state")),
            timeframe="today 12-m",
            include_related=True,
        )
        if category_slug
        else {
            "status": "not_requested",
            "message": "Select a business category to load Google Trends relative interest.",
            "relative_interest": [],
            "monthly_relative_interest": [],
            "direction": None,
            "change_pct": None,
            "keyword": None,
            "geo": None,
            "geo_label": None,
        }
    )

    population = _population_summary(lat, lon, radius)

    entries = [
        _category_signals(
            category_row,
            local_searches,
            raw_local_counts,
            surveys,
            survey_counts,
            trend,
            category_slug,
            population,
            competitor_counts if (category_slug is None or category_slug == category_row["slug"]) else {},
            total_competitors,
            min_group,
        )
        for category_row in DEMAND_CATEGORIES
    ]

    if category_slug:
        for entry in entries:
            if entry["slug"] != category_slug and entry["competitor_count"] is not None:
                entry["competitor_count"] = None
                entry["competitor_pressure"] = None

    ranked = sorted(
        entries,
        key=lambda row: (
            row["opportunity_score"] is not None,
            row["opportunity_score"] or 0,
            row["demand_score"] or 0,
            row["global_search_count"],
        ),
        reverse=True,
    )
    scored = [row for row in ranked if row["opportunity_score"] is not None]
    top = scored[0] if scored else None
    selected_entry = (
        next((row for row in entries if row["slug"] == category_slug), None)
        if category_slug
        else None
    )

    heatmap = _modeled_heatmap(
        lat,
        lon,
        radius,
        businesses,
        (selected_entry or top or {}).get("demand_score"),
        competitors_available,
    )
    alternatives = _alternative_points(heatmap, lat, lon, radius)

    confidence = (
        selected_entry["confidence"]
        if selected_entry
        else (top["confidence"] if top else "very_low")
    )
    data_sources = _integration_statuses(
        local_searches, surveys, osm, places, trend, population
    )

    payload_out = {
        "is_demo": False,
        "source": (
            "GRAM-SETU de-identified platform analytics + voluntary surveys + "
            "live public APIs where configured"
        ),
        "location": {
            "label": _location_label(payload),
            "state": _clean(payload.get("state")),
            "district": _clean(payload.get("district")),
            "taluk": _clean(payload.get("taluk")),
            "village": _clean(payload.get("village")),
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "radius_km": radius,
            "coordinate_source": coordinate_source,
        },
        "category": (
            {"slug": category["slug"], "label": category["label"]} if category else None
        ),
        "searches": local_searches,
        "surveys": surveys,
        "trends": trend,
        "competitors": {
            "status": osm.get("status"),
            "source": osm.get("source"),
            "live": osm.get("live"),
            "message": osm.get("message"),
            "total": total_competitors,
            "counts_by_category": {
                slug: count for slug, count in competitor_counts.items() if count
            },
            "businesses": businesses,
            "fresh_fetched_at": _now().isoformat(),
        },
        "population": population,
        "categories": ranked,
        "top_category": top,
        "selected_category": selected_entry,
        "map": {
            "center": {"latitude": round(lat, 6), "longitude": round(lon, 6)},
            "radius_km": radius,
            "competitors": _competitor_geojson(businesses),
            "demand_heatmap": heatmap,
        },
        "alternatives": alternatives,
        "integration_status": data_sources,
        "privacy": {
            "de_identified_search_events": True,
            "no_individual_search_history": True,
            "no_names_or_phone_numbers": True,
            "no_telecom_data": True,
            "min_group_size": min_group,
            "location_counts_suppressed_below_min_group": True,
            "survey_consent_required": True,
            "note": (
                "Location-level counts below the minimum group size are suppressed. "
                "Trends and opportunity scores are relative/modelled, not measured "
                "transaction volumes."
            ),
        },
        "methodology": {
            "opportunity_formula": (
                "0.60 * relative demand + 0.20 * population signal + "
                "0.20 * (100 - competitor pressure); weights adapt when inputs are missing."
            ),
            "demand_signals": (
                "Internal local search index (45%), local survey index (30%), "
                "Google Trends relative interest (25%); weights renormalise when missing."
            ),
            "population_source": "Google Earth Engine GHSL P2023A 2020 (if configured).",
            "competitor_source": "OpenStreetMap live query; Google Places optional.",
            "confidence": confidence,
            "note": (
                "Scores are decision-support indicators, not guarantees. Validate "
                "with local customer conversations before investing."
            ),
        },
        "generated_at": _now().isoformat(),
    }

    analysis = LocalDemandAnalysis(
        user_id=user.id,
        state=_clean(payload.get("state")),
        district=_clean(payload.get("district")),
        taluk=_clean(payload.get("taluk")),
        village=_clean(payload.get("village")),
        latitude=lat,
        longitude=lon,
        radius_km=radius,
        category=category_slug,
        total_searches=local_searches.get("local_total") or 0,
        survey_responses=surveys.get("local_total") or 0,
        population=int(population["population"]) if population.get("population") else None,
        competitor_count=len(businesses),
        top_category=top["slug"] if top else None,
        top_opportunity_score=top["opportunity_score"] if top else None,
        confidence=confidence,
        is_demo=False,
        data_sources=data_sources,
        payload=payload_out,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    payload_out["id"] = analysis.id
    payload_out["created_at"] = analysis.created_at.isoformat()
    return payload_out


def create_search_event(db: Session, payload: dict) -> dict:
    if not payload.get("consent"):
        raise ValueError("Consent is required to record a de-identified search event.")
    category = validate_category(payload.get("category"))
    event = LocalSearchEvent(
        category=category["slug"],
        state=_clean(payload.get("state")),
        district=_clean(payload.get("district")),
        taluk=_clean(payload.get("taluk")),
        village=_clean(payload.get("village")),
        latitude=float(payload["latitude"]) if payload.get("latitude") is not None else None,
        longitude=float(payload["longitude"]) if payload.get("longitude") is not None else None,
        radius_km=float(payload.get("radius_km", 5.0)),
        source=(_clean(payload.get("source")) or "internal_search")[:40],
    )
    db.add(event)
    db.commit()
    return {
        "id": event.id,
        "recorded": True,
        "category": category["slug"],
        "privacy_note": (
            "Stored without user id, IP address or free-text query. Used only in "
            "aggregate and suppressed below the privacy threshold."
        ),
    }


def create_survey(db: Session, payload: dict) -> dict:
    if not payload.get("consent"):
        raise ValueError("Consent is required to record a voluntary survey response.")
    category = validate_category(payload.get("category"))
    survey = LocalCustomerSurvey(
        category=category["slug"],
        demand_level=payload["demand_level"],
        current_source=payload.get("current_source", "local"),
        state=_clean(payload.get("state")),
        district=_clean(payload.get("district")),
        taluk=_clean(payload.get("taluk")),
        village=_clean(payload.get("village")),
        latitude=float(payload["latitude"]) if payload.get("latitude") is not None else None,
        longitude=float(payload["longitude"]) if payload.get("longitude") is not None else None,
        radius_km=float(payload.get("radius_km", 5.0)),
        consent=True,
    )
    db.add(survey)
    db.commit()
    return {
        "id": survey.id,
        "recorded": True,
        "category": category["slug"],
        "privacy_note": (
            "Only structured demand fields and consent are stored; no names, phone "
            "numbers or free text. Results are aggregated and suppressed below the "
            "privacy threshold."
        ),
    }


def analyse(db: Session, user: User, payload: dict) -> dict:
    return _build_analysis(db, payload, user)


def public_payload(analysis: LocalDemandAnalysis) -> dict:
    data = dict(analysis.payload or {})
    data["id"] = analysis.id
    data["created_at"] = analysis.created_at.isoformat()
    data["updated_at"] = analysis.updated_at.isoformat()
    return data


def get_analysis(db: Session, user: User, analysis_id: str) -> LocalDemandAnalysis | None:
    return db.scalar(
        select(LocalDemandAnalysis).where(
            LocalDemandAnalysis.id == analysis_id,
            LocalDemandAnalysis.user_id == user.id,
        )
    )


def list_analyses(db: Session, user: User, limit: int = 20) -> list[dict]:
    rows = db.scalars(
        select(LocalDemandAnalysis)
        .where(LocalDemandAnalysis.user_id == user.id)
        .order_by(LocalDemandAnalysis.created_at.desc())
        .limit(max(1, min(limit, 100)))
    ).all()
    return [
        {
            "id": row.id,
            "category": row.category,
            "location": {
                "state": row.state,
                "district": row.district,
                "taluk": row.taluk,
                "village": row.village,
                "latitude": row.latitude,
                "longitude": row.longitude,
                "radius_km": row.radius_km,
            },
            "top_category": row.top_category,
            "top_opportunity_score": row.top_opportunity_score,
            "confidence": row.confidence,
            "population": row.population,
            "competitor_count": row.competitor_count,
            "is_demo": row.is_demo,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


def overview(db: Session, user: User) -> dict:
    since = _since()
    global_rows = db.execute(
        select(LocalSearchEvent.category, func.count())
        .where(LocalSearchEvent.created_at >= since)
        .group_by(LocalSearchEvent.category)
    ).all()
    global_counts = _count_map(global_rows)
    total = sum(global_counts.values())
    categories = [
        {
            "slug": category["slug"],
            "label": category["label"],
            "searches": global_counts.get(category["slug"], 0),
            "share_pct": _share(global_counts.get(category["slug"], 0), total),
        }
        for category in DEMAND_CATEGORIES
    ]
    categories.sort(key=lambda row: row["searches"], reverse=True)

    survey_total = (
        db.scalar(
            select(func.count()).select_from(LocalCustomerSurvey).where(
                LocalCustomerSurvey.created_at >= since,
                LocalCustomerSurvey.consent == True,  # noqa: E712
            )
        )
        or 0
    )
    latest = db.scalar(
        select(LocalDemandAnalysis)
        .where(LocalDemandAnalysis.user_id == user.id)
        .order_by(LocalDemandAnalysis.created_at.desc())
        .limit(1)
    )
    return {
        "platform": {
            "window_days": max(1, int(settings.DEMAND_TREND_MONTHS)) * 31,
            "total_search_events": total,
            "total_survey_responses": int(survey_total),
            "categories": categories,
            "note": (
                "Platform-wide aggregate counts; no individual search history is "
                "exposed or reconstructable."
            ),
        },
        "latest_analysis": public_payload(latest) if latest else None,
        "integrations": [
            google_trends.status(),
            places_service.status(),
            gee_service.status(),
            {
                "name": "OpenStreetMap",
                "enabled": True,
                "configured": True,
                "status": "ready",
                "detail": "Used live for competitor locations and geocoding.",
            },
        ],
        "categories": [
            {"slug": category["slug"], "label": category["label"]}
            for category in DEMAND_CATEGORIES
        ],
        "privacy": {
            "min_group_size": max(2, int(settings.DEMAND_MIN_GROUP_SIZE)),
            "de_identified_search_events": True,
            "note": (
                "Location-level statistics below the minimum group size are "
                "suppressed. Search events contain no user id, IP or free text."
            ),
        },
    }
