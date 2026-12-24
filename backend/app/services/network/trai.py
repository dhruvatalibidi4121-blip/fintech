"""TRAI (Telecom Regulatory Authority of India) data for a state.

Published figures are copied from TRAI's own reports, because TRAI releases them
as PDFs and not through an API. To update them, replace the tables below and the
dates in REPORTS. MySpeed results are fetched live from data.gov.in when
DATA_GOV_API_KEY is set.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from dataclasses import dataclass

import httpx

from app.core.config import settings
from app.services.network import oskit, traffic

ANUBHAV_URL = "https://anubhav.trai.gov.in"
REPORTS = {
    "usage": {"name": "Performance Indicators, quarter ending Sep 2026",
              "url": "https://www.trai.gov.in/sites/default/files/2026-12/QPIR_01122026.pdf"},
    "operators": {"name": "Subscription data, end of Oct 2026 (Press Release 166/2026)",
                  "url": "https://www.trai.gov.in/sites/default/files/2026-12/PR_No166of2026.pdf"},
}

# TRAI reports by telecom service area, which can cover more than one state.
AREAS = {
    "Andhra Pradesh": ["andhra pradesh", "telangana"],
    "Assam": ["assam"],
    "Bihar": ["bihar", "jharkhand"],
    "Delhi": ["delhi"],
    "Gujarat": ["gujarat", "dadra and nagar haveli and daman and diu"],
    "Haryana": ["haryana"],
    "Himachal Pradesh": ["himachal pradesh"],
    "Jammu & Kashmir": ["jammu and kashmir", "ladakh"],
    "Karnataka": ["karnataka"],
    "Kerala": ["kerala", "lakshadweep"],
    "Madhya Pradesh": ["madhya pradesh", "chhattisgarh"],
    "Maharashtra": ["maharashtra", "goa"],
    "North East": ["arunachal pradesh", "manipur", "meghalaya", "mizoram", "nagaland", "tripura"],
    "Odisha": ["odisha", "orissa"],
    "Punjab": ["punjab", "chandigarh"],
    "Rajasthan": ["rajasthan"],
    "Tamil Nadu": ["tamil nadu", "puducherry"],
    "Uttar Pradesh": ["uttar pradesh", "uttarakhand"],
    "West Bengal": ["west bengal", "sikkim", "andaman and nicobar islands"],
}

# Rural mobile connections per 100 people (Table 1.14), rural internet
# subscribers per 100 (Table 1.42), call minutes per user a month (Annexure 2.1).
# None: TRAI gives no clear rural figure, so the national average is used.
# Kerala uses its all-area figures: TRAI's rural ones exceed 250 per 100 people.
_USAGE: dict[str, tuple[float | None, float | None, int | None]] = {
    "Andhra Pradesh": (80.11, 62.67, 969),
    "Assam": (59.49, 49.08, 1043),
    "Bihar": (46.20, 37.48, 1205),
    "Delhi": (None, None, 680),
    "Gujarat": (72.26, 60.50, 745),
    "Haryana": (69.08, 58.50, 833),
    "Himachal Pradesh": (93.34, 67.70, 972),
    "Jammu & Kashmir": (73.31, 62.17, 1069),
    "Karnataka": (75.23, 62.66, 832),
    "Kerala": (119.97, 101.43, 687),
    "Madhya Pradesh": (46.63, 39.57, 892),
    "Maharashtra": (65.63, 56.50, 793),
    "North East": (66.49, 58.34, 956),
    "Odisha": (64.00, 50.65, 1054),
    "Punjab": (67.22, 59.25, 776),
    "Rajasthan": (58.64, 46.17, 928),
    "Tamil Nadu": (76.42, 62.48, 914),
    "Uttar Pradesh": (51.48, None, None),
    "West Bengal": (60.40, None, 1137),
}

# Mobile SIMs (Annexure II), including SIMs in machines. TRAI does not split
# those out by state; nationally Airtel holds 61.13% of the 148.88 million.
# "Others" is MTNL. Uttar Pradesh is East + West.
_SUBSCRIBERS: dict[str, dict[str, int]] = {
    area: dict(zip(("Airtel", "Vi", "BSNL", "Jio", "Others"), row))
    for area, row in {
        "Andhra Pradesh": (40453182, 8737737, 7810706, 33174863, 0),
        "Assam": (15405055, 1489338, 2908166, 10434611, 0),
        "Bihar": (50350050, 7553056, 5588047, 46420819, 0),
        "Delhi": (42212420, 17566909, 0, 20929576, 116655),
        "Gujarat": (16161791, 20358749, 3323307, 34639585, 0),
        "Haryana": (8008495, 6179028, 4876627, 8344828, 0),
        "Himachal Pradesh": (3645154, 388127, 1826248, 3677007, 0),
        "Jammu & Kashmir": (7164839, 262388, 865997, 6169986, 0),
        "Karnataka": (45960814, 7889550, 4888193, 27230531, 0),
        "Kerala": (9955345, 12888585, 9157784, 11409901, 0),
        "Madhya Pradesh": (18752840, 12632652, 5226869, 51806024, 0),
        "Maharashtra": (35137464, 20639913, 5390093, 44900216, 0),
        "North East": (6898990, 582318, 1334873, 4791557, 0),
        "Odisha": (13497942, 1529250, 5522319, 19052511, 0),
        "Punjab": (14307074, 5586865, 4151349, 11967019, 0),
        "Rajasthan": (26580974, 8051898, 6214770, 28890083, 0),
        "Tamil Nadu": (34265417, 14291047, 7851497, 25653818, 0),
        "Uttar Pradesh": (65637149, 28653130, 13821840, 72370079, 0),
        "West Bengal": (19518950, 9880658, 2610026, 27054386, 0),
    }.items()
}

# Service quality, Sep 2026 (Annexure 4.1). Only areas checked against the report.
QUALITY_LIMITS = {"downtime_pct": 1.5, "call_setup_pct": 95.0, "call_drop_pct": 2.0,
                  "packet_drop_pct": 2.0, "latency_ms": 50.0}
_QUALITY: dict[str, dict[str, tuple[float, ...]]] = {
    "Karnataka": {
        "Airtel": (0.09, 99.52, 1.02, 0.37, 30.0),
        "BSNL": (0.17, 97.85, 1.07, 0.45, 26.0),
        "Jio": (0.02, 99.45, 0.44, 0.04, 9.5),
        "Vi": (0.05, 99.52, 0.49, 0.19, 27.0),
    },
}


@dataclass(frozen=True)
class Usage:
    area: str | None  # None when the state is not recognised
    phones_per_100: float
    internet_per_100: float
    call_minutes: float
    national: tuple[str, ...]  # which figures are national averages


def service_area(state: str) -> str | None:
    name = " ".join(state.lower().replace("&", " and ").split())
    return next((area for area, states in AREAS.items() if name in states), None)


def usage(state: str) -> Usage:
    area = service_area(state)
    phones, internet, minutes = _USAGE.get(area or "", (None, None, None))
    missing = tuple(label for label, value in
                    (("connections", phones), ("internet users", internet), ("call minutes", minutes))
                    if value is None)
    return Usage(area,
                 traffic.PHONES_PER_100 if phones is None else phones,
                 traffic.INTERNET_PER_100 if internet is None else internet,
                 traffic.CALL_MINUTES_PER_MONTH if minutes is None else minutes,
                 missing)


# --------------------------------------------------------------- MySpeed

MYSPEED_RESOURCE = "ade6e644-91b8-4d27-97ba-e8c42c48f278"
MYSPEED_YEAR = 2025  # latest year in the open dataset
MIN_TESTS = 30  # fewer tests than this say little about an operator
_OPERATORS = {"JIO": "Jio", "AIRTEL": "Airtel", "CELLONE": "BSNL", "BSNL": "BSNL",
              "IDEA": "Vi", "VODAFONE": "Vi", "VI INDIA": "Vi"}
_MYSPEED_AREAS = {"Odisha": {"orissa"}, "Uttar Pradesh": {"up east", "up west"},
                  "Tamil Nadu": {"tamil nadu", "chennai"}}
_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

speed_cache = oskit.LRUCache(capacity=40, ttl_seconds=24 * 3600)


def summarise_tests(records: list[dict], area: str) -> dict | None:
    """Middle (median) 4G download speed for each operator in the area."""
    names = _MYSPEED_AREAS.get(area, {area.lower()})
    speeds: dict[str, list[float]] = defaultdict(list)
    months: set[tuple[int, int]] = set()
    for row in records:
        try:
            operator = _OPERATORS.get(str(row["operator"]).strip().upper())
            if (operator is None or str(row["lsa"]).strip().lower() not in names
                    or str(row["technology"]).upper() != "4G" or str(row["download"]).lower() != "download"):
                continue
            speed = float(row["speed_kbps"]) / 1000
            month = (int(row["year"]), int(row["month"]))
        except (KeyError, TypeError, ValueError):
            continue
        speeds[operator].append(speed)
        months.add(month)
    rows = [{"operator": op, "median_mbps": round(statistics.median(v), 1), "tests": len(v)}
            for op, v in speeds.items() if len(v) >= MIN_TESTS]
    if not rows:
        return None
    first, last = min(months), max(months)
    period = f"{_MONTHS[last[1] - 1]} {last[0]}"
    if first != last:
        period = f"{_MONTHS[first[1] - 1]} {first[0]} to {period}"
    return {"period": period, "rows": sorted(rows, key=lambda r: -r["median_mbps"])}


def measured_speeds(area: str | None) -> tuple[dict | None, str]:
    """Return (summary, reason it is missing)."""
    if area is None:
        return None, "TRAI has no matching area for this state."
    if not settings.DATA_GOV_API_KEY:
        return None, "Add a free data.gov.in key to show speeds measured by TRAI MySpeed users."
    cached = speed_cache.get(area)
    if cached is not None:
        return cached, ""
    records: list[dict] = []
    for name in sorted(_MYSPEED_AREAS.get(area, {area})):
        name = name.title().replace("Up ", "UP ")
        try:
            resp = httpx.get(
                f"{settings.DATA_GOV_API_URL.rstrip('/')}/{MYSPEED_RESOURCE}",
                params={"api-key": settings.DATA_GOV_API_KEY, "format": "json", "limit": 10000,
                        "filters[year]": MYSPEED_YEAR, "filters[lsa]": name},
                timeout=12.0,
            )
            if resp.status_code in (401, 403):
                return None, "data.gov.in rejected the API key."
            resp.raise_for_status()
            records += resp.json().get("records") or []
        except Exception:  # noqa: BLE001 - never surface the URL, it holds the key
            return None, "data.gov.in did not respond."
    summary = summarise_tests(records, area)
    if summary is None:
        return None, "data.gov.in returned too few MySpeed tests for this area."
    speed_cache.put(area, summary)
    return summary, ""


def report(state: str) -> dict:
    """Everything the TRAI section of the page shows."""
    use = usage(state)
    subscribers = _SUBSCRIBERS.get(use.area or "", {})
    total = sum(subscribers.values())
    quality = _QUALITY.get(use.area or "", {})
    speeds, speed_note = measured_speeds(use.area)
    return {
        "area": use.area,
        "covers": len(AREAS.get(use.area or "", [])) > 1,
        "phones_per_100": use.phones_per_100,
        "internet_per_100": use.internet_per_100,
        "call_minutes": use.call_minutes,
        "data_gb": traffic.DATA_GB_PER_MONTH,
        "national": list(use.national),
        "operators": sorted(({
            "operator": op, "subscribers": n, "share_pct": round(100 * n / total, 1),
        } for op, n in subscribers.items() if n), key=lambda r: -r["subscribers"]),
        "quality": [{"operator": op, **dict(zip(QUALITY_LIMITS, row))} for op, row in quality.items()],
        "quality_limits": QUALITY_LIMITS,
        "speeds": speeds,
        "speed_note": speed_note,
        "reports": REPORTS,
        "anubhav_url": ANUBHAV_URL,
    }
