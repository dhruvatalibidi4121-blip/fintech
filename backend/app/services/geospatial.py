"""Geospatial business intelligence for rural catchment planning.

Combines OpenStreetMap (Nominatim + Overpass) live data, the Census lookup and
an explainable opportunity model. Every figure is served with its source and a
confidence label; live data is never silently replaced with invented counts.
"""

from __future__ import annotations

import math
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import GeospatialAnalysis, User
from app.services import geo, market
from app.services.report import ReportPDF, _safe_multi_cell, _section

_ACCESSIBILITY_QUERY = (
    "[out:json][timeout:20];"
    "("
    'node["amenity"~"^(school|college|hospital|clinic|pharmacy|bus_station|'
    'marketplace|bank|police|post_office)$"](around:{r},{lat},{lon});'
    'way["amenity"~"^(school|college|hospital|clinic|bus_station|marketplace|bank)$"]'
    "(around:{r},{lat},{lon});"
    'way["highway"~"^(primary|secondary|tertiary)$"](around:{r},{lat},{lon});'
    ");out center tags 200;"
)

_GROUP_TAGS = {
    "education": {"school", "college", "university"},
    "healthcare": {"hospital", "clinic", "pharmacy", "doctors"},
    "transport": {"bus_station", "bus_stop", "taxi"},
    "commerce": {"marketplace", "bank", "atm", "post_office"},
    "safety": {"police", "fire_station"},
}


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    return geo.haversine_km(lat1, lon1, lat2, lon2)


def fetch_accessibility(lat: float, lon: float, radius_km: float) -> dict:
    """Count nearby civic infrastructure via Overpass; fall back gracefully."""
    r = int(radius_km * 1000)
    query = _ACCESSIBILITY_QUERY.format(r=r, lat=lat, lon=lon)
    facilities: list[dict] = []
    data = geo.overpass_post(query)
    live = data is not None
    for el in (data or {}).get("elements", []):
        center = el.get("center") or {"lat": el.get("lat"), "lon": el.get("lon")}
        flat, flon = center.get("lat"), center.get("lon")
        if flat is None or flon is None:
            continue
        tags = el.get("tags", {}) or {}
        if el.get("type") == "way" and tags.get("highway"):
            kind = "road"
            name = tags.get("name") or f"{tags.get('highway')} road"
        else:
            kind = tags.get("amenity", "other")
            name = tags.get("name") or kind.replace("_", " ").title()
        facilities.append(
            {
                "name": name,
                "kind": kind,
                "latitude": float(flat),
                "longitude": float(flon),
                "distance_km": _haversine(lat, lon, float(flat), float(flon)),
            }
        )

    counts = {group: 0 for group in _GROUP_TAGS}
    counts["roads"] = 0
    for f in facilities:
        if f["kind"] == "road":
            counts["roads"] += 1
            continue
        for group, kinds in _GROUP_TAGS.items():
            if f["kind"] in kinds:
                counts[group] += 1
                break

    weights = {
        "education": 22,
        "healthcare": 22,
        "transport": 18,
        "commerce": 18,
        "safety": 10,
        "roads": 10,
    }
    score = 0.0
    for key, weight in weights.items():
        present = counts.get(key, 0)
        score += weight * (1 - math.exp(-present / 3))
    score = round(min(100.0, score), 1)

    return {
        "live": live,
        "source": (
            "OpenStreetMap / Overpass (live query)"
            if live
            else "OpenStreetMap unavailable — accessibility unavailable"
        ),
        "counts": counts,
        "facilities": sorted(facilities, key=lambda f: f["distance_km"])[:80],
        "score": score,
        "assumptions": (
            "Counts are facilities mapped in OpenStreetMap within the radius. "
            "An unmapped facility is not proof that it does not exist."
        ),
    }


def _grid_heatmap(
    lat: float,
    lon: float,
    radius_km: float,
    competitors: list,
    population: int,
    accessibility_score: float,
) -> dict:
    """Return a GeoJSON grid of opportunity scores across the catchment."""
    steps = 7
    span = radius_km / 111.0
    lat_step = (2 * span) / (steps - 1)
    lon_step = (2 * span) / (steps - 1) / max(0.2, math.cos(math.radians(lat)))
    features: list[dict] = []
    for i in range(steps):
        for j in range(steps):
            plat = lat - span + i * lat_step
            plon = lon - span + j * lon_step
            dist = _haversine(lat, lon, plat, plon)
            if dist > radius_km:
                continue
            nearby = sum(
                1 for c in competitors if _haversine(plat, plon, c.latitude, c.longitude) <= 1.2
            )
            centrality = max(0.0, 1 - dist / max(radius_km, 0.001))
            pop_signal = min(1.0, population / 6000)
            access_signal = accessibility_score / 100.0
            score = (
                40 * centrality
                + 25 * pop_signal
                + 20 * access_signal
                + 15 * (1 - min(1.0, nearby / 5))
            )
            score = round(max(0.0, min(100.0, score)), 1)
            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [round(plon, 6), round(plat, 6)],
                    },
                    "properties": {
                        "score": score,
                        "distance_km": round(dist, 2),
                        "nearby_competitors": nearby,
                    },
                }
            )
    return {"type": "FeatureCollection", "features": features}


def _competitor_geojson(competitors: list) -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [c.longitude, c.latitude],
                },
                "properties": {
                    "name": c.name,
                    "category": c.category,
                    "distance_km": c.distance_km,
                    "source": c.source,
                    "is_demo": c.is_demo,
                },
            }
            for c in competitors
        ],
    }


def _ai_analysis(
    location_label: str,
    population: dict,
    competitors: list,
    gaps: list,
    accessibility: dict,
    heatmap: dict,
    opportunity_score: float,
    is_demo: bool,
) -> dict:
    """Deterministic, explainable narrative (works without any LLM)."""
    scores = [f["properties"]["score"] for f in heatmap["features"]]
    best = max(scores) if scores else 0
    counts = accessibility.get("counts", {})
    strengths: list[str] = []
    risks: list[str] = []
    steps: list[str] = []

    if population.get("live"):
        strengths.append(
            f"Population is grounded in Census of India 2011 for {population.get('area_name')}."
        )
    else:
        risks.append(
            "Population is a demonstration estimate; verify with a local household survey."
        )
    if accessibility.get("live"):
        strengths.append(
            f"{counts.get('education', 0)} education, {counts.get('healthcare', 0)} health "
            f"and {counts.get('transport', 0)} transport facilities are mapped nearby."
        )
    else:
        risks.append("Accessibility could not be verified from OpenStreetMap.")
    if gaps:
        top = gaps[0]
        steps.append(
            f"Validate demand for {top['category_name']} — map listings show a {top['gap_level']} gap."
        )
    if competitors and not any(c.is_demo for c in competitors):
        strengths.append(f"{len(competitors)} live competitor listings mapped in OpenStreetMap.")
    else:
        risks.append("Some competitor points are demonstration data, not live listings.")

    steps.append("Walk the catchment and confirm footfall, rent and supply before investing.")
    if opportunity_score >= 65:
        verdict = "Promising catchment — proceed to a detailed feasibility report."
    elif opportunity_score >= 45:
        verdict = "Mixed catchment — validate the highest-scoring zone before committing."
    else:
        verdict = "Weak signals — test with low fixed cost or a different location."

    return {
        "engine": "rule-based",
        "verdict": verdict,
        "summary": (
            f"{location_label}: opportunity {opportunity_score}/100, best heatmap cell "
            f"{best}/100, {len(competitors)} mapped competitor(s)."
        ),
        "strengths": strengths,
        "risks": risks,
        "next_steps": steps,
        "confidence": "low" if is_demo else "medium",
    }


def run_analysis(db: Session, user: User, payload: dict) -> GeospatialAnalysis:
    radius = float(payload.get("radius_km", 5.0))
    category = payload.get("category") or None
    lat, lon = payload.get("latitude"), payload.get("longitude")
    coordinate_source = "User-selected map point"
    if lat is None or lon is None:
        lat, lon, coordinate_source = geo.resolve_coordinates(
            payload.get("state", ""),
            payload.get("district", ""),
            payload.get("block", ""),
            payload.get("village", ""),
        )

    competitors, comp_source, is_live = geo.fetch_nearby_businesses(
        lat, lon, radius, category
    )
    if not is_live:
        competitors = geo.demo_competitors(
            lat, lon, radius, market._seed(str(lat), str(lon), category or "all")
        )

    population = market.estimate_population(
        payload.get("state", ""),
        payload.get("district", ""),
        payload.get("block", ""),
        payload.get("village", ""),
        radius,
    )
    accessibility = fetch_accessibility(lat, lon, radius)
    gaps = market.compute_gaps(competitors, population["population"])

    density = population["population"] / max(1.0, math.pi * radius * radius)
    whitespace = 1 - min(1.0, len(competitors) / 12)
    opportunity_score = round(
        min(
            100.0,
            30 * min(1.0, density / 400)
            + 25 * (accessibility["score"] / 100.0)
            + 25 * whitespace
            + 20 * (1 if population.get("live") else 0.5),
        ),
        1,
    )
    heatmap = _grid_heatmap(
        lat,
        lon,
        radius,
        competitors,
        population["population"],
        accessibility["score"],
    )

    label = payload.get("label") or ", ".join(
        p
        for p in [
            payload.get("village"),
            payload.get("block"),
            payload.get("district"),
            payload.get("state"),
        ]
        if p
    ) or f"{lat:.4f}, {lon:.4f}"

    is_demo = not (is_live and population.get("live"))
    ai = _ai_analysis(
        label,
        population,
        competitors,
        gaps,
        accessibility,
        heatmap,
        opportunity_score,
        is_demo,
    )

    data_sources = [
        {
            "name": "OpenStreetMap / Overpass",
            "freshness": "live query" if is_live else "unavailable",
            "live": is_live,
            "used_for": "Competitors and civic infrastructure",
        },
        {
            "name": "Census of India 2011 / MoSPI",
            "freshness": population.get("source", "unavailable"),
            "live": bool(population.get("live")),
            "used_for": "Population and households",
        },
        {
            "name": "OpenStreetMap / Nominatim",
            "freshness": coordinate_source,
            "live": "Nominatim" in coordinate_source or "map point" in coordinate_source,
            "used_for": "Geocoding",
        },
    ]

    analysis = GeospatialAnalysis(
        user_id=user.id,
        title=label[:200],
        latitude=float(lat),
        longitude=float(lon),
        radius_km=radius,
        category=category,
        population=int(population["population"]),
        competitor_count=len(competitors),
        opportunity_score=opportunity_score,
        accessibility_score=accessibility["score"],
        data_source=f"{comp_source} · {population.get('source', 'population unavailable')}",
        confidence="medium" if not is_demo else "low",
        is_demo=is_demo,
        payload={
            "location": {
                "label": label,
                "state": payload.get("state", ""),
                "district": payload.get("district", ""),
                "block": payload.get("block", ""),
                "village": payload.get("village", ""),
                "coordinate_source": coordinate_source,
            },
            "center": [round(float(lon), 6), round(float(lat), 6)],
            "radius_km": radius,
            "category": category,
            "population": population,
            "accessibility": {
                k: v for k, v in accessibility.items() if k != "facilities"
            },
            "facilities": accessibility["facilities"],
            "competitors": _competitor_geojson(competitors),
            "competitor_list": [
                {
                    "id": f"{c.name}-{c.latitude}-{c.longitude}",
                    "name": c.name,
                    "category": c.category,
                    "latitude": c.latitude,
                    "longitude": c.longitude,
                    "distance_km": c.distance_km,
                    "source": c.source,
                    "is_demo": c.is_demo,
                }
                for c in competitors
            ],
            "heatmap": heatmap,
            "gaps": gaps,
            "opportunity_score": opportunity_score,
            "ai": ai,
            "data_sources": data_sources,
            "is_demo": is_demo,
            "confidence": "medium" if not is_demo else "low",
        },
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


def public_payload(analysis: GeospatialAnalysis) -> dict:
    payload = dict(analysis.payload or {})
    payload.update(
        {
            "id": analysis.id,
            "title": analysis.title,
            "created_at": analysis.created_at.isoformat(),
            "is_demo": analysis.is_demo,
            "confidence": analysis.confidence,
        }
    )
    return payload


def build_report(payload: dict, language: str = "en") -> bytes:
    labels = {
        "title": "GRAM-SETU AI  ·  Geospatial Business Intelligence",
        "subtitle": "From Assistance to Sustainability",
        "prepared_for": "Prepared for",
        "location": "Catchment",
        "generated": "Generated",
        "footer": "AI planning estimates only — verify on the ground.",
        "page": "Page",
        "sections": {},
    }
    pdf = ReportPDF(lang=language, labels=labels)
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()
    pdf.ln(2)

    location = payload.get("location", {})
    center = payload.get("center", [0, 0])
    _section(pdf, "1. Catchment Overview")
    rows = [
        ("Location", location.get("label") or "—"),
        ("Coordinates", f"{float(center[1]):.5f}, {float(center[0]):.5f}"),
        ("Radius", f"{payload.get('radius_km', 0)} km"),
        ("Category focus", (payload.get("category") or "All categories").replace("_", " ")),
        ("Opportunity score", f"{payload.get('opportunity_score', 0)} / 100"),
        ("Confidence", str(payload.get("confidence", "low")).title()),
    ]
    for key, value in rows:
        pdf._font("B", 9.5)
        pdf.cell(45, 6, key)
        pdf._font("", 9.5)
        _safe_multi_cell(pdf, 0, 6, str(value))

    pop = payload.get("population", {})
    access = payload.get("accessibility", {})
    _section(pdf, "2. Population & Accessibility")
    _safe_multi_cell(
        pdf,
        0,
        5.5,
        f"Population: {pop.get('population', 0):,} · Households: "
        f"{pop.get('households', 0):,} · Source: {pop.get('source', 'unavailable')}",
    )
    counts = access.get("counts", {})
    _safe_multi_cell(
        pdf,
        0,
        5.5,
        f"Accessibility score: {access.get('score', 0)}/100 · Education "
        f"{counts.get('education', 0)} · Healthcare {counts.get('healthcare', 0)} · "
        f"Transport {counts.get('transport', 0)} · Commerce {counts.get('commerce', 0)}",
    )
    if pop.get("assumptions"):
        _safe_multi_cell(pdf, 0, 5.5, f"Assumptions: {pop['assumptions']}")

    _section(pdf, "3. Competitor Mapping")
    competitors = payload.get("competitor_list", [])
    _safe_multi_cell(
        pdf,
        0,
        5.5,
        f"{len(competitors)} mapped listings"
        + (" (contains demonstration data)." if payload.get("is_demo") else " (live)."),
    )
    for c in competitors[:20]:
        _safe_multi_cell(
            pdf,
            0,
            5,
            f"- {c.get('name')} ({str(c.get('category', '')).replace('_', ' ')}) "
            f"· {c.get('distance_km')} km · {c.get('source')}",
        )

    _section(pdf, "4. Opportunity Heatmap")
    heat = payload.get("heatmap", {}).get("features", [])
    if heat:
        scores = [f["properties"]["score"] for f in heat]
        best = max(scores)
        top_cells = sorted(heat, key=lambda f: f["properties"]["score"], reverse=True)[:5]
        _safe_multi_cell(
            pdf,
            0,
            5.5,
            f"Peak opportunity {best}/100 across {len(heat)} sampled cells. "
            "Top zones (lon, lat, score):",
        )
        for cell in top_cells:
            lon, lat = cell["geometry"]["coordinates"]
            _safe_multi_cell(
                pdf,
                0,
                5,
                f"- {lat:.4f}, {lon:.4f} · score {cell['properties']['score']} "
                f"· {cell['properties']['nearby_competitors']} nearby listings",
            )
    else:
        _safe_multi_cell(pdf, 0, 5.5, "Heatmap unavailable.")

    ai = payload.get("ai", {})
    _section(pdf, "5. AI Geospatial Analysis")
    _safe_multi_cell(pdf, 0, 5.5, f"Verdict: {ai.get('verdict', '—')}")
    _safe_multi_cell(pdf, 0, 5.5, ai.get("summary", ""))
    for title, key in (
        ("Strengths", "strengths"),
        ("Risks", "risks"),
        ("Next steps", "next_steps"),
    ):
        items = ai.get(key) or []
        if not items:
            continue
        pdf._font("B", 9.5)
        pdf.cell(0, 6, title, new_x="LMARGIN", new_y="NEXT")
        pdf._font("", 9.5)
        for item in items:
            _safe_multi_cell(pdf, 0, 5.5, f"- {item}")

    _section(pdf, "6. Data Sources & Disclaimer")
    for source in payload.get("data_sources", []):
        _safe_multi_cell(
            pdf,
            0,
            5,
            f"- {source.get('name')}: {source.get('freshness')} "
            f"({source.get('used_for', '')})",
        )
    _safe_multi_cell(
        pdf,
        0,
        5.5,
        "This report is a planning aid generated from open geospatial data and "
        "documented estimates. It is not an official survey, loan approval or "
        "guarantee of business performance. Verify footfall, rent and supply locally.",
    )
    _safe_multi_cell(pdf, 0, 5, f"Generated {datetime.now():%d %b %Y %H:%M}")
    return bytes(pdf.output())
