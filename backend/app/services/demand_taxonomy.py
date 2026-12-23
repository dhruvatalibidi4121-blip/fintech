"""Taxonomy for the Mobile Search & Local Demand Intelligence module.

Each category has one Google Trends keyword (relative interest only), one
Google Places text query, and a set of OpenStreetMap tags. Tags may overlap;
the first category in this ordered list wins during broad competitor sweeps.
"""

from __future__ import annotations

from typing import Any

DEMAND_CATEGORIES: list[dict[str, Any]] = [
    {
        "slug": "grocery",
        "label": "Grocery shops",
        "trend_keyword": "grocery store",
        "places_query": "grocery store",
        "osm_tags": (
            "shop=convenience",
            "shop=supermarket",
            "shop=greengrocer",
            "shop=general",
            "shop=grocery",
        ),
    },
    {
        "slug": "pharmacy",
        "label": "Pharmacies",
        "trend_keyword": "medical store",
        "places_query": "pharmacy medical store",
        "osm_tags": ("amenity=pharmacy", "healthcare=pharmacy", "shop=chemist"),
    },
    {
        "slug": "restaurant",
        "label": "Restaurants",
        "trend_keyword": "restaurant",
        "places_query": "restaurant",
        "osm_tags": (
            "amenity=restaurant",
            "amenity=fast_food",
            "amenity=cafe",
            "amenity=food_court",
        ),
    },
    {
        "slug": "medical_clinic",
        "label": "Medical clinics",
        "trend_keyword": "clinic",
        "places_query": "medical clinic doctor",
        "osm_tags": (
            "amenity=clinic",
            "amenity=doctors",
            "healthcare=clinic",
            "healthcare=doctor",
        ),
    },
    {
        "slug": "fertilizer",
        "label": "Fertilizer shops",
        "trend_keyword": "fertilizer",
        "places_query": "fertilizer shop",
        "osm_tags": ("shop=agrarian", "shop=fertilizer", "shop=garden_centre"),
    },
    {
        "slug": "agri_equipment",
        "label": "Agricultural equipment shops",
        "trend_keyword": "agricultural equipment",
        "places_query": "agricultural equipment shop",
        "osm_tags": (
            "craft=agricultural_engines",
            "shop=machinery",
            "shop=agricultural_machinery",
        ),
    },
    {
        "slug": "mobile_repair",
        "label": "Mobile repair shops",
        "trend_keyword": "mobile repair",
        "places_query": "mobile phone repair shop",
        "osm_tags": (
            "shop=mobile_phone",
            "craft=electronics_repair",
            "shop=phone_repair",
        ),
    },
    {
        "slug": "electronics",
        "label": "Electronics stores",
        "trend_keyword": "electronics store",
        "places_query": "electronics store",
        "osm_tags": (
            "shop=electronics",
            "shop=appliance",
            "shop=computer",
            "shop=hifi",
        ),
    },
    {
        "slug": "clothing",
        "label": "Clothing stores",
        "trend_keyword": "clothing store",
        "places_query": "clothing store",
        "osm_tags": ("shop=clothes", "shop=fabric", "shop=fashion"),
    },
    {
        "slug": "bakery",
        "label": "Bakeries",
        "trend_keyword": "bakery",
        "places_query": "bakery",
        "osm_tags": ("shop=bakery", "shop=confectionery"),
    },
    {
        "slug": "education",
        "label": "Educational centres",
        "trend_keyword": "coaching classes",
        "places_query": "coaching classes educational centre",
        "osm_tags": (
            "amenity=school",
            "amenity=college",
            "amenity=university",
            "amenity=language_school",
            "office=educational_institution",
            "amenity=prep_school",
        ),
    },
    {
        "slug": "banking",
        "label": "ATMs and banking services",
        "trend_keyword": "ATM",
        "places_query": "ATM bank",
        "osm_tags": (
            "amenity=bank",
            "amenity=atm",
            "office=financial",
            "amenity=bureau_de_change",
        ),
    },
    {
        "slug": "hardware",
        "label": "Hardware stores",
        "trend_keyword": "hardware store",
        "places_query": "hardware store",
        "osm_tags": (
            "shop=hardware",
            "shop=doityourself",
            "shop=paint",
            "shop=building_materials",
        ),
    },
    {
        "slug": "dairy",
        "label": "Dairy shops",
        "trend_keyword": "dairy milk",
        "places_query": "dairy milk shop",
        "osm_tags": ("shop=dairy", "amenity=dairy", "shop=milk"),
    },
]

CATEGORY_BY_SLUG: dict[str, dict[str, Any]] = {
    category["slug"]: category for category in DEMAND_CATEGORIES
}

TAG_TO_CATEGORY: dict[str, str] = {}
for _category in DEMAND_CATEGORIES:
    for _tag in _category["osm_tags"]:
        TAG_TO_CATEGORY.setdefault(_tag, _category["slug"])


def category_by_slug(slug: str | None) -> dict[str, Any] | None:
    if not slug:
        return None
    return CATEGORY_BY_SLUG.get(slug.strip().lower())


def validate_category(slug: str | None) -> dict[str, Any]:
    category = category_by_slug(slug)
    if not category:
        raise ValueError(
            "Unknown business category. Use one of: "
            + ", ".join(c["slug"] for c in DEMAND_CATEGORIES)
        )
    return category


def public_categories() -> list[dict[str, Any]]:
    return [
        {
            "slug": c["slug"],
            "label": c["label"],
            "trend_keyword": c["trend_keyword"],
            "places_query": c["places_query"],
            "osm_tag_count": len(c["osm_tags"]),
        }
        for c in DEMAND_CATEGORIES
    ]


def all_osm_tags() -> list[str]:
    seen: set[str] = set()
    tags: list[str] = []
    for category in DEMAND_CATEGORIES:
        for tag in category["osm_tags"]:
            if tag not in seen:
                seen.add(tag)
                tags.append(tag)
    return tags
