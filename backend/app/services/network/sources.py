"""Where the data comes from. Every function reports whether it is real.

Each live source is optional: if a key is missing or the network fails, the
caller gets a plain reason and a clearly labelled fallback.
"""

from __future__ import annotations

import logging
import math
import random
import re
import threading
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx

from app.core.config import settings
from app.services.network import oskit

# httpx logs full URLs at INFO level, and the OpenCelliD key is part of the URL.
logging.getLogger("httpx").setLevel(logging.WARNING)

log = logging.getLogger("gramsetu.network")

USER_AGENT = {"User-Agent": "GramSetuAI/1.0 (rural-entrepreneurship-platform)"}
IST = timezone(timedelta(hours=5, minutes=30))
KM_PER_DEGREE = 111.32

TILE_KM = 1.95  # OpenCelliD allows at most 4 sq km per search
TILE_THREADS = 8
MAX_REQUESTS_AT_ONCE = 4
SITE_MERGE_KM = 0.2  # cells closer than this are treated as one tower

tower_cache = oskit.LRUCache(capacity=64, ttl_seconds=24 * 3600)
trend_cache = oskit.LRUCache(capacity=40, ttl_seconds=3600)


@dataclass
class Tower:
    id: str
    lat: float
    lon: float
    cells: dict[str, int]  # technology -> number of cells


@dataclass
class TowerData:
    towers: list[Tower]
    tag: str  # "real" or "demo"
    source: str
    note: str
    tiles: int = 0
    tiles_failed: int = 0
    peak_requests: int = 0
    threads_used: int = 0


@dataclass
class Trend:
    data: list[float]  # share of a day's internet use in each hour, IST
    tag: str  # "live" or "demo"
    source: str
    note: str
    updated: str | None = None


def offset(lat: float, lon: float, north_km: float, east_km: float) -> tuple[float, float]:
    return (
        lat + north_km / KM_PER_DEGREE,
        lon + east_km / (KM_PER_DEGREE * math.cos(math.radians(lat))),
    )


def flat_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance over a few kilometres, treating the ground as flat."""
    dy = (lat2 - lat1) * KM_PER_DEGREE
    dx = (lon2 - lon1) * KM_PER_DEGREE * math.cos(math.radians(lat1))
    return math.hypot(dx, dy)


# --------------------------------------------------------------- towers


def search_tiles(lat: float, lon: float, radius_km: float) -> list[str]:
    """Split the circle into boxes small enough for OpenCelliD, centre first."""
    n = math.ceil(2 * radius_km / TILE_KM)
    size = 2 * radius_km / n
    tiles = []
    for i in range(n):
        for j in range(n):
            south, west = -radius_km + i * size, -radius_km + j * size
            near_y = min(max(0.0, south), south + size)
            near_x = min(max(0.0, west), west + size)
            if math.hypot(near_x, near_y) >= radius_km:
                continue  # this corner box lies outside the circle
            a = offset(lat, lon, south, west)
            b = offset(lat, lon, south + size, west + size)
            centre = math.hypot(south + size / 2, west + size / 2)
            tiles.append((centre, f"{a[0]:.6f},{a[1]:.6f},{b[0]:.6f},{b[1]:.6f}"))
    return [box for _, box in sorted(tiles)]


def group_cells(cells: list[dict]) -> list[Tower]:
    """Merge cells into towers. One tower usually carries many cells."""
    towers: list[Tower] = []
    seen: set[tuple] = set()
    for cell in sorted(cells, key=lambda c: -int(c.get("samples") or 0)):
        radio = str(cell.get("radio", "")).upper()
        radio = {"NBIOT": "LTE", "CDMA": "GSM"}.get(radio, radio)
        ident = (cell.get("radio"), cell.get("mcc"), cell.get("mnc"), cell.get("lac"),
                 cell.get("tac"), cell.get("cellid"))
        if radio not in ("GSM", "UMTS", "LTE", "NR") or ident in seen:
            continue
        seen.add(ident)
        lat, lon = float(cell["lat"]), float(cell["lon"])
        for tower in towers:
            if flat_km(tower.lat, tower.lon, lat, lon) <= SITE_MERGE_KM:
                tower.cells[radio] = tower.cells.get(radio, 0) + 1
                break
        else:
            towers.append(Tower(f"T{len(towers) + 1}", lat, lon, {radio: 1}))
    return towers


class SourceError(Exception):
    """Carries a message that is safe to show to the user."""


def _opencellid(lat: float, lon: float, radius_km: float) -> TowerData:
    tiles = search_tiles(lat, lon, radius_km)
    gate = oskit.Gate(MAX_REQUESTS_AT_ONCE)
    stop = threading.Event()  # set when a bad key or daily limit makes more calls useless
    reasons: list[str] = []

    def fetch(box: str) -> list[dict] | None:
        with gate:
            if stop.is_set():
                return None
            try:
                resp = httpx.get(
                    f"{settings.OPENCELLID_URL.rstrip('/')}/cell/getInArea",
                    params={"key": settings.OPENCELLID_API_KEY, "BBOX": box,
                            "format": "json", "limit": 50},
                    headers=USER_AGENT, timeout=8.0,
                )
                body = resp.json()
            except Exception:  # noqa: BLE001 - never surface the URL, it holds the key
                reasons.append("OpenCelliD did not respond")
                if len(reasons) >= 3:
                    stop.set()
                return None
            code = body.get("code") if isinstance(body, dict) else None
            if isinstance(body, dict) and isinstance(body.get("cells"), list):
                return body["cells"]
            if code == 1:
                return []  # nothing recorded in this box
            if code in (2, 7) or resp.status_code in (401, 429):
                reasons.insert(0, "OpenCelliD rejected the API key" if code == 2 or resp.status_code == 401
                               else "OpenCelliD daily limit reached")
                stop.set()
            else:
                reasons.append("OpenCelliD returned an error")
            return None

    results, threads = oskit.run_threads(fetch, tiles, TILE_THREADS)
    failed = sum(r is None for r in results)
    if failed == len(tiles):
        raise SourceError(reasons[0] if reasons else "OpenCelliD did not respond")
    cells = [c for r in results if r for c in r]
    note = "Crowd-sourced positions, so they are approximate and some towers may be missing."
    if failed:
        note += f" {failed} of {len(tiles)} map tiles could not be read."
    if any(r and len(r) >= 50 for r in results):
        note += " Crowded tiles are limited to 50 cells."
    return TowerData(group_cells(cells), "real", "OpenCelliD (CC BY-SA 4.0)", note,
                     tiles=len(tiles), tiles_failed=failed,
                     peak_requests=gate.peak, threads_used=threads)


def overpass(query: str) -> list[dict]:
    """Ask OpenStreetMap's query server, then the backup server if that fails."""
    reason = "OpenStreetMap did not respond"
    for url in filter(None, (settings.OSM_OVERPASS_URL, settings.OSM_OVERPASS_BACKUP_URL)):
        try:
            resp = httpx.post(url, data={"data": query}, headers=USER_AGENT, timeout=16.0)
            if resp.status_code != 200:
                busy = resp.status_code in (429, 502, 503, 504)
                reason = ("OpenStreetMap is busy" if busy
                          else f"OpenStreetMap refused the request (code {resp.status_code})")
                log.warning("%s: HTTP %s", url, resp.status_code)
                continue
            body = resp.json()
            # An overloaded server can answer 200 with an error note and no data.
            if "error" in str(body.get("remark", "")):
                reason = "OpenStreetMap is busy"
                log.warning("%s: %s", url, body["remark"])
                continue
            return body["elements"]
        except Exception as exc:  # noqa: BLE001 - network optional
            log.warning("%s: %s", url, type(exc).__name__)
    raise SourceError(reason)


def _openstreetmap(lat: float, lon: float, radius_km: float) -> TowerData:
    around = f"(around:{int(radius_km * 1000)},{lat},{lon})"
    query = (
        "[out:json][timeout:12];("
        f'nwr["tower:type"="communication"]{around};'
        f'nwr["communication:mobile_phone"="yes"]{around};'
        ");out center tags 200;"
    )
    towers = []
    for el in overpass(query):
        point = el.get("center") or el
        if point.get("lat") is None or point.get("lon") is None:
            continue
        # The map gives the position only, so assume a common six-cell 4G site.
        towers.append(Tower(f"T{len(towers) + 1}", float(point["lat"]), float(point["lon"]), {"LTE": 6}))
    return TowerData(towers, "real", "OpenStreetMap contributors (ODbL)",
                     "Real positions, but the equipment on each tower is assumed (4G, 6 cells).")


def demo_towers(lat: float, lon: float, radius_km: float, count: int, reason: str) -> TowerData:
    rng = random.Random(f"{lat:.3f},{lon:.3f},{radius_km}")
    kits = [{"LTE": 6}, {"LTE": 6}, {"LTE": 3, "NR": 3}, {"GSM": 3, "LTE": 3}]
    towers = []
    for i in range(count):
        dist = radius_km * 0.95 * math.sqrt(rng.random())
        angle = rng.uniform(0, 2 * math.pi)
        tlat, tlon = offset(lat, lon, dist * math.cos(angle), dist * math.sin(angle))
        towers.append(Tower(f"T{i + 1}", round(tlat, 6), round(tlon, 6), dict(rng.choice(kits))))
    return TowerData(towers, "demo", "Demonstration towers",
                     f"{reason} These positions are made up for the demo.")


def load_towers(lat: float, lon: float, radius_km: float, demo_count: int,
                location_known: bool) -> tuple[TowerData, bool]:
    """Return (towers, came_from_cache). Order: OpenCelliD, OpenStreetMap, demo."""
    if not location_known:
        return demo_towers(lat, lon, radius_km, demo_count, "The village could not be located."), False

    key = (round(lat, 3), round(lon, 3), radius_km, bool(settings.OPENCELLID_API_KEY))
    cached = tower_cache.get(key)
    if cached is not None:
        return cached, True

    reasons = []
    finders = [_openstreetmap]
    if settings.OPENCELLID_API_KEY:
        finders.insert(0, _opencellid)
    else:
        reasons.append("No OpenCelliD key is set.")
    for find in finders:
        try:
            found = find(lat, lon, radius_km)
        except SourceError as exc:
            reasons.append(f"{exc}.")
            continue
        found.towers = [t for t in found.towers if flat_km(lat, lon, t.lat, t.lon) <= radius_km]
        if found.towers:
            if reasons:
                found.note = " ".join([*reasons, found.note])
            if not found.tiles_failed:
                tower_cache.put(key, found)
            return found, False
        reasons.append(f"{found.source.split(' (')[0]} lists no towers here.")
    return demo_towers(lat, lon, radius_km, demo_count, " ".join(reasons)), False


# --------------------------------------------------------------- hourly pattern

# Assumed typical day, hour 0 to 23. Used for calls always, and for internet
# use only when Cloudflare Radar is unavailable.
_TYPICAL_CALLS = [1, .5, .3, .3, .6, 2, 4, 6, 7.5, 8, 8, 7.5, 7, 6, 5.5, 5.5, 6, 7, 8, 8.5, 8, 6, 4, 2]
_TYPICAL_DATA = [3, 2, 1.3, 1, 1, 1.4, 2.3, 3.2, 3.8, 4.1, 4.3, 4.5, 4.8, 5, 4.8, 4.6, 4.6, 4.9, 5.3, 5.9, 6.6, 7, 6.6, 5]


def _shares(values: list[float]) -> list[float]:
    total = sum(values)
    return [v / total for v in values]


CALL_PATTERN = _shares(_TYPICAL_CALLS)


def _plain(name: str) -> str:
    name = re.sub(r"[^a-z ]", " ", name.lower().replace("&", " and "))
    name = re.sub(r"\b(state of|union territory of|nct of|national capital territory of)\b", " ", name)
    return " ".join(name.split())


def _radar(path: str, params: dict) -> dict:
    resp = httpx.get(
        f"{settings.CLOUDFLARE_API_URL.rstrip('/')}/radar/{path}", params=params,
        headers={**USER_AGENT, "Authorization": f"Bearer {settings.CLOUDFLARE_API_TOKEN}"},
        timeout=10.0,
    )
    if resp.status_code in (401, 403):
        raise SourceError("Cloudflare rejected the API token")
    resp.raise_for_status()
    return resp.json()["result"]


def hourly_shares(timestamps: list[str], values: list) -> list[float] | None:
    """Average each India-time hour across all days, as shares of one day."""
    sums, counts = Counter(), Counter()
    for stamp, value in zip(timestamps, values):
        moment = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(IST)
        sums[moment.hour] += float(value)
        counts[moment.hour] += 1
    if len(counts) < 24 or sum(sums.values()) <= 0:
        return None
    return _shares([sums[h] / counts[h] for h in range(24)])


def _cloudflare_trend(state: str) -> Trend:
    regions = _radar("geolocations", {"location": "IN", "limit": 100, "format": "json"})
    geo_id = next((g["geoId"] for g in regions.get("geolocations", [])
                   if g.get("type") == "ADM1" and _plain(g.get("name", "")) == _plain(state)), None)
    params = {"dateRange": "7d", "aggInterval": "1h", "format": "json", "name": "main"}
    params |= {"geoId": geo_id} if geo_id else {"location": "IN"}
    result = _radar("http/timeseries", params)
    series = result.get("main") or result.get("serie_0") or {}
    shares = hourly_shares(series.get("timestamps", []), series.get("values", []))
    if shares is None:
        raise SourceError("Cloudflare sent an incomplete week of data")
    place = state if geo_id else "all of India"
    return Trend(shares, "live", "Cloudflare Radar (CC BY-NC 4.0)",
                 f"Internet activity in {place} over the last 7 days, averaged by hour.",
                 result.get("meta", {}).get("lastUpdated"))


def load_trend(state: str) -> Trend:
    reason = "No Cloudflare token is set."
    if settings.CLOUDFLARE_API_TOKEN:
        cached = trend_cache.get(_plain(state))
        if cached is not None:
            return cached
        try:
            trend = _cloudflare_trend(state)
            trend_cache.put(_plain(state), trend)
            return trend
        except SourceError as exc:
            reason = f"{exc}."
        except Exception:  # noqa: BLE001 - network optional
            reason = "Cloudflare did not respond."
    return Trend(_shares(_TYPICAL_DATA), "demo", "Typical daily pattern", f"{reason} Using an assumed day.")
