"""Combine towers, people and usage into one coverage result."""

from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from app.core.config import settings
from app.services import market
from app.services.network import oskit, people, places, radio, sources, traffic, trai

# DoT "Telecom at a Glance": 840,167 towers (Sep 2025) for about 1.46 billion people.
PEOPLE_PER_TOWER = 1740
MAX_DEMO_TOWERS = 40
GRID_STEPS = 18  # sample points from the centre to the edge
WORKERS = 4
WEAK_MARGIN_DB = 10


def _sample_rows(lat: float, lon: float, radius_km: float) -> list[list[tuple[float, float]]]:
    """Evenly spaced points covering the circle, as rows for the threads."""
    step = radius_km / GRID_STEPS
    rows = []
    for i in range(-GRID_STEPS, GRID_STEPS + 1):
        row = [
            sources.offset(lat, lon, i * step, j * step)
            for j in range(-GRID_STEPS, GRID_STEPS + 1)
            if i * i + j * j <= GRID_STEPS * GRID_STEPS
        ]
        rows.append(row)
    return rows


def _best_tower(towers: list[sources.Tower], lat: float, lon: float, area: str):
    """Tower with the strongest usable signal at a point, and its margin in dB."""
    best, best_margin = None, float("-inf")
    for tower in towers:
        distance = sources.flat_km(lat, lon, tower.lat, tower.lon)
        for tech in tower.cells:
            margin = radio.signal_margin_db(tech, distance, area)
            if margin > best_margin:
                best, best_margin = tower, margin
    return best, best_margin


def _tower_report(tower: sources.Tower, served: float, area: str, distance_km: float,
                  data_pattern: list[float], use: trai.Usage) -> dict:
    phones = served * use.phones_per_100 / 100
    online = served * use.internet_per_100 / 100
    cells = sum(tower.cells.values())
    capacity = sum(traffic.CELL_MBPS[t] * n for t, n in tower.cells.items())
    channels = sum(traffic.VOICE_CHANNELS[t] * n for t, n in tower.cells.items())
    # Average speed of the cells people use, weighted by how much each one carries.
    cell_speed = sum(traffic.CELL_MBPS[t] ** 2 * n for t, n in tower.cells.items()) / capacity

    hours = []
    for hour in range(24):
        calls, erlangs = traffic.call_load(phones, sources.CALL_PATTERN[hour], use.call_minutes)
        demand = traffic.data_load_mbps(online, data_pattern[hour])
        load = demand / capacity
        blocking = traffic.erlang_b(erlangs / cells, round(channels / cells))
        hours.append({
            "calls_per_hour": round(calls),
            "erlangs": round(erlangs, 2),
            "on_calls": round(erlangs),  # Erlangs are the average number of calls at once
            "online": round(traffic.people_online(demand, online)),
            "data_mbps": round(demand, 1),
            "load_pct": round(load * 100, 1),
            "blocking_pct": round(blocking * 100, 2),
            "speed_mbps": round(traffic.user_speed_mbps(cell_speed, load), 1),
            "status": traffic.status_for(load, blocking),
        })
    best = max(tower.cells, key=lambda t: radio.range_km(t, area))
    return {
        "id": tower.id,
        "latitude": tower.lat,
        "longitude": tower.lon,
        "distance_km": round(distance_km, 2),
        "technologies": [radio.RADIOS[t].label for t in ("GSM", "UMTS", "LTE", "NR") if t in tower.cells],
        "cells": cells,
        "range_km": round(radio.range_km(best, area), 2),
        "people": round(served),
        "capacity_mbps": round(capacity, 1),
        "channels": channels,
        "hours": hours,
    }


def _schedule_demo(tower: dict, hour: int) -> dict:
    """Show scheduling on a small, made-up set of jobs sized by the tower's load."""
    load = min(1.0, tower["hours"][hour]["load_pct"] / 100)
    users = 2 + round(load * 3)
    jobs = [{"name": f"D{i + 1}", "kind": "data", "arrival": 0, "slots": 3 + i % 2} for i in range(users)]
    jobs += [{"name": f"C{i + 1}", "kind": "call", "arrival": 2 + 4 * i, "slots": 1} for i in range(3)]
    return {
        "tower": tower["id"],
        "jobs": jobs,
        "priority_rr": oskit.schedule_priority_rr(jobs),
        "fcfs": oskit.schedule_fcfs(jobs),
    }


def _insight(margin: float, speed_at_peak: float | None, tag: str) -> dict:
    if speed_at_peak is None:
        level, text = "poor", (
            "No mapped tower reaches the village centre with a usable signal. Check the signal at the exact "
            "shop location before relying on UPI, and keep a cash or offline option."
        )
    elif margin < WEAK_MARGIN_DB or speed_at_peak < 2:
        level, text = "fair", (
            "UPI and messaging should mostly work, but payments may be slow at the busiest hours. "
            "Keep a second SIM from another operator as a backup."
        )
    else:
        level, text = "good", (
            "UPI, WhatsApp orders and online listings should work through the day, including the busiest hours."
        )
    if tag == "demo":
        text += " This is based on demo towers, so do not use it for a real decision."
    return {"level": level, "text": text}


def analyse(state: str, district: str, block: str, village: str, radius_km: float,
            latitude: float | None = None, longitude: float | None = None) -> dict:
    if latitude is None or longitude is None:
        spot = places.locate(state, district, block, village)
    else:
        spot = places.Place(latitude, longitude, True, "Coordinates you provided")
    latitude, longitude, location_known = spot.lat, spot.lon, spot.known

    census = market.estimate_population(
        state, *(places.census_name(name) for name in (district, block, village)), radius_km)
    population = census["population"]
    area = radio.area_type(census["density_per_sqkm"])
    expected = max(1, round(population / PEOPLE_PER_TOWER))

    # These wait on different websites, so threads let them wait together.
    with ThreadPoolExecutor(max_workers=4) as pool:
        towers_job = pool.submit(sources.load_towers, latitude, longitude, radius_km,
                                 max(2, min(MAX_DEMO_TOWERS, expected)), location_known)
        trend_job = pool.submit(sources.load_trend, state)
        around_job = pool.submit(people.load_surroundings, latitude, longitude, radius_km, location_known)
        trai_job = pool.submit(trai.report, state)
        found, cached = towers_job.result()
        trend, around, trai_report = trend_job.result(), around_job.result(), trai_job.result()
    use = trai.usage(state)
    towers = found.towers
    # Free maps miss towers. Without this, a few mapped towers would seem to
    # carry everyone and all look overloaded.
    map_share = min(1.0, len(towers) / expected) if found.tag == "real" else 1.0

    # Step 1: threads walk the sample points and add people to shared totals.
    rows, shaped = people.place_people(
        _sample_rows(latitude, longitude, radius_km), population, around.settlements)
    points = sum(len(r) for r in rows)
    area_per_point = math.pi * radius_km**2 / points
    totals = oskit.Totals()
    weak_spots: list[dict] = []

    def cover_row(row: list[people.Point]) -> None:
        for point in row:
            tower, margin = _best_tower(towers, point.lat, point.lon, area)
            if margin < 0:
                totals.add(none=point.people)
                level = "none"
            else:
                level = "strong" if margin >= WEAK_MARGIN_DB else "weak"
                totals.add(**{level: point.people, f"tower:{tower.id}": point.people * map_share})
            if level != "strong":
                weak_spots.append({"latitude": round(point.lat, 5), "longitude": round(point.lon, 5), "level": level})

    _, row_threads = oskit.run_threads(cover_row, rows, WORKERS)

    # Step 2: one job per tower works out its load for all 24 hours.
    def report_tower(t: sources.Tower) -> dict:
        report = _tower_report(t, totals.values.get(f"tower:{t.id}", 0.0), area,
                               sources.flat_km(latitude, longitude, t.lat, t.lon), trend.data, use)
        report["people_near"] = round(people.people_near(rows, t.lat, t.lon, area_per_point))
        report["shops_near"] = people.shops_near(around.shops, t.lat, t.lon)
        return report

    reports, tower_threads = oskit.run_threads(report_tower, towers, WORKERS)
    average_near = sum(t["people_near"] for t in reports) / len(reports)
    for t in reports:
        t["potential"] = people.potential(t["people_near"], average_near)
    reports.sort(key=lambda t: t["distance_km"])

    hourly = [{
        "hour": h,
        "calls": sum(t["hours"][h]["calls_per_hour"] for t in reports),
        "data_mbps": round(sum(t["hours"][h]["data_mbps"] for t in reports), 1),
    } for h in range(24)]
    busy_hour = max(range(24), key=lambda h: hourly[h]["data_mbps"])
    busiest = max(reports, key=lambda t: t["hours"][busy_hour]["load_pct"])

    here, here_margin = _best_tower(towers, latitude, longitude, area)
    here_report = next(t for t in reports if t["id"] == here.id) if here_margin >= 0 else None
    here_speed = min(h["speed_mbps"] for h in here_report["hours"]) if here_report else None

    signed = [{"id": t["id"], "people": t["people"], **t["hours"][busy_hour]} for t in reports]
    signed = [{k: t[k] for k in ("id", "status", *traffic.SIGNED_FIELDS)} for t in signed]
    peak = busiest["hours"][busy_hour]
    call_peak = max(busiest["hours"], key=lambda h: h["erlangs"])

    return {
        "place": {"village": village, "district": district, "state": state,
                  "latitude": latitude, "longitude": longitude, "radius_km": radius_km, "area_type": area,
                  "problem": spot.problem},
        "is_demo": found.tag == "demo",
        "population": population,
        "map_share_pct": round(map_share * 100),
        "expected_towers": expected,
        "coverage": {k: round(100 * totals.values.get(k, 0.0) / population, 1) for k in ("strong", "weak", "none")},
        "weak_spots": weak_spots,
        "towers": reports,
        "people": {"near_km": people.NEAR_KM, "average_near": round(average_near), "shaped": shaped,
                   "shops_known": around.available, "problem": around.problem,
                   "population_known": not census["is_demo"]},
        "hourly": hourly,
        "busy_hour": busy_hour,
        "current_hour": datetime.now(sources.IST).hour,
        "centre": {"tower": here_report["id"] if here_report else None,
                   "signal_margin_db": round(here_margin, 1), "slowest_speed_mbps": here_speed},
        "insight": _insight(here_margin, here_speed, found.tag),
        "sources": [
            {"name": "Tower locations", "tag": found.tag, "source": found.source, "note": found.note},
            {"name": "Internet use through the day", "tag": trend.tag, "source": trend.source,
             "note": trend.note, "updated": trend.updated},
            {"name": "Population", "tag": "demo" if census["is_demo"] else "real",
             "source": census["source"], "note": census["assumptions"]},
            {"name": "Where people live", "tag": "estimated",
             "source": "Census total placed using OpenStreetMap villages and towns (ODbL)" if shaped
             else "Census total spread evenly",
             "note": f"{len(around.settlements)} mapped places used. {people.SETTLED_SHARE:.0%} of people are placed "
                     "around them and the rest evenly." if shaped
             else f"{around.problem or 'Too few villages are mapped here'}, so nobody could be placed."},
            {"name": "Shops", "tag": "real" if around.available else "demo",
             "source": "OpenStreetMap contributors (ODbL)" if around.available else "Not available",
             "note": "Volunteers add shops to this map, so many village shops are missing." if around.available
             else f"{around.problem}, so no shops are shown."},
            {"name": "Calls and data per person", "tag": "real",
             "source": f"TRAI {trai.REPORTS['usage']['name']}",
             "note": f"{use.call_minutes} call minutes and {traffic.DATA_GB_PER_MONTH} GB per user a month. "
                     f"Averages for {use.area or 'all of India'}, except data use"
                     f"{''.join(', ' + n for n in use.national) if use.area else ''}, "
                     "which is the all-India average. Your village may differ."},
            {"name": "Calls, load and range per tower", "tag": "estimated", "source": "Calculated on this page",
             "note": "Operators keep per-tower figures private. Tower capacity, power and height are assumed."},
            {"name": "Location", "tag": "real" if location_known else "demo", "source": spot.source, "note": spot.problem},
        ],
        "trai": trai_report,
        "signature": {"value": traffic.sign(signed, settings.SECRET_KEY), "towers": signed},
        "how": {
            "path_loss": {"rows": [{
                "technology": r.label, "freq_mhz": r.freq_mhz, "min_signal_dbm": r.min_signal_dbm,
                "loss_1km_db": round(radio.path_loss_db(r.freq_mhz, 1, area), 1),
                "range_km": round(radio.range_km(t, area), 2),
            } for t, r in radio.RADIOS.items()]},
            "erlang": {
                "tower": busiest["id"], "erlangs": call_peak["erlangs"], "channels": busiest["channels"],
                "blocking_pct": call_peak["blocking_pct"], "channels_2g": traffic.VOICE_CHANNELS["GSM"],
                "blocking_2g_pct": round(100 * traffic.erlang_b(
                    call_peak["erlangs"], traffic.VOICE_CHANNELS["GSM"]), 2),
            },
            "bandwidth": {"tower": busiest["id"], "demand_mbps": peak["data_mbps"],
                          "capacity_mbps": busiest["capacity_mbps"], "load_pct": peak["load_pct"],
                          "speed_mbps": peak["speed_mbps"]},
            "threads": {"workers": WORKERS, "rows": len(rows), "points": points,
                        "threads_seen": max(row_threads, tower_threads), "towers": len(towers)},
            "mutex": {"updates": totals.updates,
                      "people_counted": round(sum(totals.values.get(k, 0) for k in ("strong", "weak", "none")))},
            "semaphore": {"limit": sources.MAX_REQUESTS_AT_ONCE, "threads": sources.TILE_THREADS,
                          "tiles": found.tiles, "peak": found.peak_requests, "from_cache": cached},
            "cache": {**sources.tower_cache.stats(), "used": cached},
            "scheduling": _schedule_demo(busiest, busy_hour),
        },
    }


def verify(towers: list[dict], signature: str) -> bool:
    return traffic.verify(towers, signature, settings.SECRET_KEY)
