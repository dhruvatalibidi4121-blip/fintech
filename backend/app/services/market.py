"""Hyperlocal market intelligence + AI business recommendation engine.

Estimates are always labelled with source, assumptions and confidence. The
engine never outputs a missing map listing as *proof* of no competition.
"""

from __future__ import annotations

import hashlib
import math

from sqlalchemy.orm import Session

from app.models import (
    BusinessCategory,
    BusinessOpportunity,
    CompetitorLocation,
    MarketAnalysis,
    User,
)
from app.services import census, geo
from app.services.catalog import CATEGORIES

POPULATION_ASSUMPTION = (
    "Demonstration baseline: rural district average household size 4.4 and a "
    "5–10 km catchment. Replace with verified Census of India / MoSPI figures "
    "for production use."
)


def _seed(*parts: str) -> int:
    return int(hashlib.sha256("|".join(parts).encode()).hexdigest(), 16) % (2**31)


def estimate_population(
    state: str, district: str, block: str, village: str, radius_km: float
) -> dict:
    """Population for the catchment, using official Census 2011 data when available.

    The official provider returns block/district totals; the catchment figure is
    derived from the official density for the requested radius. If no verified
    area matches, a clearly-labelled demonstration estimate is returned.
    """
    official = census.lookup_area(state, district, block, village)
    if official:
        catchment_area = math.pi * radius_km * radius_km
        effective_area = min(catchment_area, official["area_sqkm"])
        population = int(round(official["density_per_sqkm"] * effective_area))
        population = max(1, min(population, official["population"]))
        household_size = (
            official["population"] / official["households"]
            if official.get("households")
            else 4.4
        )
        households = max(1, int(round(population / household_size)))
        level_label = (
            "block/sub-district" if official["level"] == "subdistrict" else "district"
        )
        return {
            "population": population,
            "households": households,
            "density_per_sqkm": official["density_per_sqkm"],
            "area_sqkm": round(catchment_area, 1),
            "source": (
                f"Census of India 2011 — {level_label} '{official['area_name']}' "
                f"(live query); {radius_km:g} km catchment derived from official density"
            ),
            "assumptions": (
                "Population and households are official Census of India 2011 totals for "
                f"{official['area_name']}. The catchment figure applies the official "
                f"population density ({official['density_per_sqkm']}/sq km) to the "
                f"{radius_km:g} km analysis radius. It is a derived estimate, not a "
                "household survey."
            ),
            "confidence": "medium",
            "is_demo": False,
            "live": True,
            "level": official["level"],
            "area_name": official["area_name"],
            "reference_population": official["population"],
            "reference_households": official["households"],
            "reference_area_sqkm": official["area_sqkm"],
        }

    seed = _seed(state, district, block, village)
    density = 240 + (seed % 260)  # people per sq km, demo band
    area = 3.14159 * radius_km * radius_km
    population = int(density * area * 0.18)
    households = max(1, int(population / 4.4))
    return {
        "population": population,
        "households": households,
        "density_per_sqkm": density,
        "area_sqkm": round(area, 1),
        "source": "Demonstration estimate — not verified census data",
        "assumptions": POPULATION_ASSUMPTION,
        "confidence": "low",
        "is_demo": True,
        "live": False,
        "level": "demonstration",
        "area_name": village or block or district,
    }


def _purchasing_power_index(population: int, seed: int) -> float:
    base = min(100.0, 30 + population / 600 + (seed % 25))
    return round(base, 1)


def _demand_index(competition_count: int, population: int, category: str | None) -> float:
    demand = min(100.0, 40 + population / 800)
    if competition_count == 0:
        demand += 6
    else:
        demand -= min(20.0, competition_count * 2.2)
    return round(max(5.0, min(100.0, demand)), 1)


def compute_gaps(competitors: list, population: int) -> list[dict]:
    counts: dict[str, int] = {}
    for c in competitors:
        counts[c.category] = counts.get(c.category, 0) + 1
    name_map = {slug: name for slug, name, *_ in CATEGORIES}
    gaps = []
    for slug, name, *_ in CATEGORIES:
        supply = counts.get(slug, 0)
        if supply <= 1:
            level = "high" if supply == 0 else "moderate"
            gaps.append(
                {
                    "category": slug,
                    "category_name": name_map.get(slug, name),
                    "supply_listings": supply,
                    "gap_level": level,
                    "note": (
                        f"Only {supply} mapped listing(s) for {name} within the radius. "
                        "An absent map listing is not proof that no competitor exists — "
                        "verify on the ground before investing."
                    ),
                }
            )
    gaps.sort(key=lambda g: (g["supply_listings"], g["category"]))
    return gaps[:8]


def run_analysis(
    db: Session,
    user: User,
    payload: dict,
) -> MarketAnalysis:
    radius = float(payload.get("radius_km", 8.0))
    category = payload.get("category")
    lat, lon = payload.get("latitude"), payload.get("longitude")
    source_label = "User-provided coordinates"
    if lat is None or lon is None:
        lat, lon, source_label = geo.resolve_coordinates(
            payload.get("state", ""), payload.get("district", ""),
            payload.get("block", ""), payload.get("village", ""),
        )

    competitors, comp_source, is_live = geo.fetch_nearby_businesses(lat, lon, radius, category)
    if not is_live:
        competitors = geo.demo_competitors(lat, lon, radius, _seed(str(lat), str(lon), category or "all"))

    pop = estimate_population(
        payload.get("state", ""), payload.get("district", ""),
        payload.get("block", ""), payload.get("village", ""), radius,
    )
    population_live = bool(pop.get("live"))
    seed = _seed(str(lat), str(lon))
    purchasing = _purchasing_power_index(pop["population"], seed)
    demand = _demand_index(len(competitors), pop["population"], category)
    potential_customers = int(pop["population"] * (0.35 + (seed % 20) / 100))
    accessibility = round(45 + (seed % 50), 1)
    gaps = compute_gaps(competitors, pop["population"])

    census_freshness = (
        pop["source"]
        if population_live
        else "not connected — demonstration estimate"
    )
    if population_live:
        population_label = (
            f"Census 2011 {pop['level']} '{pop['area_name']}' (live)"
        )
    else:
        population_label = "population: demonstration estimate"

    analysis = MarketAnalysis(
        user_id=user.id,
        radius_km=radius,
        population=pop["population"],
        households=pop["households"],
        potential_customers=potential_customers,
        purchasing_power_index=purchasing,
        demand_index=demand,
        accessibility_score=accessibility,
        competitor_count=len(competitors),
        data_source=f"{comp_source} · {population_label} · {source_label}",
        confidence="medium" if (is_live and population_live) else "low",
        is_demo=not (is_live and population_live),
        payload={
            "latitude": lat,
            "longitude": lon,
            "state": payload.get("state", ""),
            "district": payload.get("district", ""),
            "block": payload.get("block", ""),
            "gram_panchayat": payload.get("gram_panchayat", ""),
            "village": payload.get("village", ""),
            "population_estimate": pop,
            "population_is_live": population_live,
            "competitor_source": comp_source,
            "coordinate_source": source_label,
            "is_live_osm": is_live,
            "gaps": gaps,
            "category": category,
            "available_capital": payload.get("available_capital", 0),
            "business_experience": payload.get("business_experience", "none"),
            "available_resources": payload.get("available_resources", ""),
            "data_sources": [
                {"name": "OpenStreetMap / Overpass", "freshness": "live query" if is_live else "unavailable", "live": is_live},
                {"name": "Census of India / MoSPI", "freshness": census_freshness, "live": population_live},
            ],
        },
    )
    db.add(analysis)
    db.flush()

    for c in competitors:
        db.add(
            CompetitorLocation(
                analysis_id=analysis.id,
                name=c.name,
                category=c.category,
                latitude=c.latitude,
                longitude=c.longitude,
                distance_km=c.distance_km,
                source=c.source,
                is_demo=c.is_demo,
            )
        )
    db.commit()
    db.refresh(analysis)
    return analysis


def _competition_level(count: int) -> str:
    if count <= 1:
        return "low"
    if count <= 3:
        return "medium"
    return "high"


def _demand_level(score: float) -> str:
    if score >= 70:
        return "high"
    if score >= 45:
        return "medium"
    return "low"


def generate_recommendations(
    db: Session,
    analysis: MarketAnalysis,
    available_capital: float,
    preferred_category: str | None,
    limit: int,
) -> list[dict]:
    competitors = (
        db.query(CompetitorLocation)
        .filter(CompetitorLocation.analysis_id == analysis.id)
        .all()
    )
    comp_by_cat: dict[str, int] = {}
    for c in competitors:
        comp_by_cat[c.category] = comp_by_cat.get(c.category, 0) + 1

    opportunities = db.query(BusinessOpportunity).all()
    categories = {c.slug: c for c in db.query(BusinessCategory).all()}
    demand = float(analysis.demand_index)
    population = int(analysis.population)
    results: list[dict] = []

    for opp in opportunities:
        comp_count = comp_by_cat.get(opp.category_slug, 0)
        competition = _competition_level(comp_count)

        # --- scoring model (weighted, explainable) ---
        demand_score = min(100.0, demand + (10 if comp_count == 0 else -min(25, comp_count * 4)))
        competition_score = {"low": 90.0, "medium": 65.0, "high": 40.0}[competition]
        capital_fit = 100.0 if available_capital >= opp.min_investment else max(
            10.0, 100.0 * (available_capital / max(1.0, opp.min_investment))
        )
        preference_bonus = 8.0 if preferred_category and opp.category_slug == preferred_category else 0.0
        score = (
            demand_score * 0.35
            + competition_score * 0.30
            + capital_fit * 0.25
            + preference_bonus
            + 5.0
        )
        score = round(max(0.0, min(100.0, score)), 1)

        investment = round((opp.min_investment + opp.max_investment) / 2, 2)
        demand_multiplier = 0.7 + demand / 200  # 0.7–1.2
        monthly_revenue = round(opp.base_monthly_revenue * demand_multiplier, 2)
        if competition == "high":
            monthly_revenue = round(monthly_revenue * 0.88, 2)
        monthly_expenses = round(monthly_revenue * (1 - opp.base_margin), 2)
        monthly_profit = round(monthly_revenue - monthly_expenses, 2)
        potential_customers = int(max(0, population * (0.25 + (100 - comp_count * 8) / 400)))
        break_even = (
            round(investment / monthly_profit, 1) if monthly_profit > 0 else 0.0
        )

        cat = categories.get(opp.category_slug)
        cat_name = cat.name if cat else opp.name
        reasoning = (
            f"{cat_name} shows a {demand_score:.0f}/100 local demand signal with "
            f"{competition} mapped competition ({comp_count} listing(s)). "
            f"Capital fit is {capital_fit:.0f}% against the estimated ₹{investment:,.0f} "
            f"investment. Projected monthly profit is ₹{monthly_profit:,.0f} giving an "
            f"estimated {break_even or '—'} month break-even. "
            + ("Your available capital covers the typical starting range. "
               if available_capital >= opp.min_investment
               else "You may need scheme financing to reach the starting investment. ")
        )

        risks = _risks_for(opp.category_slug, competition)
        payload = {
            "demand_score": round(demand_score, 1),
            "competition_score": competition_score,
            "capital_fit": round(capital_fit, 1),
            "competitor_listings": comp_count,
            "competition_level": competition,
            "demand_level": _demand_level(demand_score),
            "investment_range": [opp.min_investment, opp.max_investment],
            "swot": _swot(cat_name, analysis, competition, opp),
            "pricing": _pricing(opp, monthly_revenue),
            "assumptions": [
                "Monthly revenue derived from demonstration baseline scaled by local demand index.",
                "Operating costs use the category's demonstration gross margin.",
                "All monetary figures are planning estimates, not guarantees.",
            ],
            "confidence": "low" if analysis.is_demo else "medium",
            "is_demo": analysis.is_demo,
        }

        results.append(
            {
                "category_slug": opp.category_slug,
                "business_name": opp.name,
                "opportunity_score": score,
                "estimated_investment": investment,
                "demand_level": _demand_level(demand_score),
                "competition_level": competition,
                "potential_customers": potential_customers,
                "monthly_expenses": monthly_expenses,
                "monthly_revenue": monthly_revenue,
                "monthly_profit": monthly_profit,
                "break_even_months": break_even,
                "risks": risks,
                "resources": opp.required_resources or [],
                "reasoning": reasoning,
                "payload": payload,
                "is_demo": analysis.is_demo,
            }
        )

    results.sort(key=lambda r: r["opportunity_score"], reverse=True)
    if preferred_category:
        results.sort(key=lambda r: (r["category_slug"] != preferred_category, -r["opportunity_score"]))
    return results[:limit]


def _risks_for(category: str, competition: str) -> list[str]:
    base = {
        "dairy": ["Milk price volatility", "Cold-chain dependency", "Seasonal yield variation"],
        "poultry": ["Disease outbreaks", "Feed price shocks", "Market price swings"],
        "fisheries": ["Water quality & weather risk", "Perishability", "Cold-chain gaps"],
        "grocery": ["Thin margins", "Inventory deadstock", "Credit sales risk"],
        "agriculture": ["Monsoon dependency", "Equipment utilisation risk", "Fuel & maintenance costs"],
        "transportation": ["Fuel price volatility", "Vehicle downtime", "Permit & insurance costs"],
    }.get(category, ["Demand seasonality", "Working-capital constraints", "Input cost inflation"])
    if competition == "high":
        base = base + ["High local competition may pressure margins"]
    return base


def _swot(cat_name: str, analysis: MarketAnalysis, competition: str, opp) -> dict:
    payload = analysis.payload or {}
    gaps = payload.get("gaps", [])
    gap_here = next((g for g in gaps if g["category"] == opp.category_slug), None)
    population = analysis.population
    return {
        "strengths": [
            f"Local catchment of ~{population:,} people (estimated).",
            f"{opp.required_resources[0] if opp.required_resources else 'Accessible local resources'} can be sourced locally.",
            "Growing rural demand for everyday goods and services.",
        ],
        "weaknesses": [
            "Limited starting capital constrains scale.",
            f"Competition assessed as {competition}.",
            "Dependence on local supply chains and working capital.",
        ],
        "opportunities": [
            (gap_here["note"] if gap_here else "Potential to capture underserved demand."),
            "Partnerships with self-help groups and cooperatives.",
            "Digital payments and government scheme financing.",
        ],
        "threats": [
            "Competitor entry may compress margins.",
            "Seasonal demand and price fluctuations.",
            "Supply-chain disruption for key inputs.",
        ],
    }


def _pricing(opp, monthly_revenue: float) -> dict:
    unit_price = round(monthly_revenue / 600, 2)
    cost = round(unit_price * (1 - opp.base_margin), 2)
    return {
        "suggested_selling_price": unit_price,
        "estimated_unit_cost": cost,
        "gross_margin_pct": round(opp.base_margin * 100, 1),
        "competitor_price_range": "Not verified — demonstration mode",
        "purchasing_power_note": "Price sensitivity is high in rural catchments; validate locally.",
        "distribution_channels": ["Direct retail", "Local haats/markets", "SHG/cooperative tie-ups"],
        "observed_market_prices": None,
        "is_ai_suggestion": True,
    }
