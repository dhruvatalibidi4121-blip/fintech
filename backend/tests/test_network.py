"""Run from the backend folder:  python -m unittest tests.test_network -v

No internet or API keys needed: live services are replaced with sample replies.
"""

import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app.core.config import settings
from app.services.network import oskit, people, places, radio, service, sources, traffic, trai, village_cells

CENSUS = {"population": 30000, "households": 7000, "density_per_sqkm": 380, "is_demo": False,
          "source": "Census test", "assumptions": "test"}


class Reply:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


def cell(lat, lon, cid, tech="LTE"):
    return {"lat": lat, "lon": lon, "mcc": 404, "mnc": 45, "lac": 1, "cellid": cid, "samples": 5, "radio": tech}


class RadioTests(unittest.TestCase):
    def test_hata_matches_hand_calculation(self):
        # 900 MHz, 40 m tower, 1.5 m phone, open land, 1 km
        self.assertAlmostEqual(radio.path_loss_db(900, 1, "rural"), 96.2, delta=0.2)

    def test_signal_is_exactly_the_minimum_at_the_range(self):
        for tech in radio.RADIOS:
            for area in ("rural", "suburban"):
                self.assertAlmostEqual(radio.signal_margin_db(tech, radio.range_km(tech, area), area), 0, places=6)

    def test_open_land_reaches_further(self):
        self.assertGreater(radio.range_km("LTE", "rural"), radio.range_km("LTE", "suburban"))


class TrafficTests(unittest.TestCase):
    def test_erlang_b_known_values(self):
        self.assertAlmostEqual(traffic.erlang_b(1, 1), 0.5)
        self.assertAlmostEqual(traffic.erlang_b(2, 2), 0.4)
        self.assertAlmostEqual(traffic.erlang_b(14.9, 22), 0.02, delta=0.001)  # standard Erlang B table
        self.assertEqual(traffic.erlang_b(0, 10), 0)

    def test_a_full_day_adds_up_to_the_trai_average(self):
        megabits = sum(traffic.data_load_mbps(1, s) * 3600 for s in sources.CALL_PATTERN)
        self.assertAlmostEqual(megabits / 8000 * traffic.DAYS_PER_MONTH, traffic.DATA_GB_PER_MONTH, places=6)

    def test_speed_never_rises_with_load(self):
        speeds = [traffic.user_speed_mbps(40, x / 100) for x in range(0, 400)]
        self.assertEqual(speeds, sorted(speeds, reverse=True))
        self.assertGreater(speeds[-1], 0)

    def test_hmac_detects_a_changed_number(self):
        row = {"id": "T1", "status": "busy", "people": 5.0, "calls_per_hour": 9, "data_mbps": 1.5,
               "load_pct": 70.0, "blocking_pct": 0.0}
        sig = traffic.sign([row], "secret")
        self.assertTrue(traffic.verify([{**row, "people": 5}], sig, "secret"))  # as JavaScript sends it
        self.assertFalse(traffic.verify([{**row, "people": 6}], sig, "secret"))
        self.assertFalse(traffic.verify([row], sig, "other secret"))


class OsTests(unittest.TestCase):
    def test_lru_evicts_the_least_recently_used(self):
        cache = oskit.LRUCache(2, 60)
        cache.put("a", 1)
        cache.put("b", 2)
        cache.get("a")
        cache.put("c", 3)
        self.assertIsNone(cache.get("b"))
        self.assertEqual((cache.get("a"), cache.get("c")), (1, 3))

    def test_cache_entries_expire(self):
        cache = oskit.LRUCache(2, -1)
        cache.put("a", 1)
        self.assertIsNone(cache.get("a"))

    def test_semaphore_limits_threads(self):
        gate = oskit.Gate(3)

        def work(_):
            with gate:
                time.sleep(0.01)

        oskit.run_threads(work, range(24), 8)
        self.assertEqual(gate.peak, 3)

    def test_mutex_loses_no_updates(self):
        totals = oskit.Totals()
        threads = [threading.Thread(target=lambda: [totals.add(x=1) for _ in range(5000)]) for _ in range(8)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(totals.values["x"], 40000)

    def test_priority_then_round_robin(self):
        jobs = [{"name": "D1", "kind": "data", "arrival": 0, "slots": 2},
                {"name": "D2", "kind": "data", "arrival": 0, "slots": 2},
                {"name": "C1", "kind": "call", "arrival": 1, "slots": 1}]
        self.assertEqual(oskit.schedule_priority_rr(jobs)["timeline"], ["D1", "C1", "D2", "D1", "D2"])
        self.assertEqual(oskit.schedule_fcfs(jobs)["timeline"], ["D1", "D1", "D2", "D2", "C1"])
        self.assertEqual(oskit.schedule_priority_rr(jobs)["avg_wait_call"], 0)

    def test_call_interrupts_a_long_quantum(self):
        jobs = [{"name": "D1", "kind": "data", "arrival": 0, "slots": 4},
                {"name": "C1", "kind": "call", "arrival": 1, "slots": 1}]
        self.assertEqual(oskit.schedule_priority_rr(jobs, 4)["timeline"], ["D1", "C1", "D1", "D1", "D1"])


class SourceTests(unittest.TestCase):
    def setUp(self):
        sources.tower_cache = oskit.LRUCache(8, 60)
        sources.trend_cache = oskit.LRUCache(8, 60)

    def test_tiles_respect_the_4_sq_km_limit(self):
        for radius in (2, 3, 4, 5):
            tiles = sources.search_tiles(12.5, 76.9, radius)
            self.assertLessEqual(len(tiles), 36)
            for tile in tiles:
                a, b, c, d = map(float, tile.split(","))
                height = sources.flat_km(a, b, c, b)
                self.assertLess(height * sources.flat_km(a, b, a, d), 4)

    def test_nearby_cells_become_one_tower_and_duplicates_are_dropped(self):
        cells = [cell(12.5, 76.9, 1), cell(12.5005, 76.9, 2), cell(12.5, 76.9, 1), cell(12.52, 76.9, 3, "NR")]
        towers = sources.group_cells(cells)
        self.assertEqual([t.cells for t in towers], [{"LTE": 2}, {"NR": 1}])

    def test_opencellid_is_used_and_cached(self):
        calls = []

        def fake_get(url, params, **_):
            calls.append(url)
            a, b, c, d = map(float, params["BBOX"].split(","))
            if len(calls) % 2:
                return Reply({"error": "Cell not found", "code": 1})
            return Reply({"count": 1, "cells": [cell((a + c) / 2, (b + d) / 2, len(calls))]})

        with patch.object(settings, "OPENCELLID_API_KEY", "k"), patch.object(sources.httpx, "get", fake_get):
            found, cached = sources.load_towers(12.5, 76.9, 3, 5, True)
            self.assertEqual((found.tag, cached), ("real", False))
            self.assertLessEqual(found.peak_requests, sources.MAX_REQUESTS_AT_ONCE)
            before = len(calls)
            self.assertTrue(sources.load_towers(12.5, 76.9, 3, 5, True)[1])
            self.assertEqual(len(calls), before)

    def test_bad_key_stops_early_and_never_leaks(self):
        calls = []

        def fake_get(*_a, **_k):
            calls.append(1)
            time.sleep(0.01)
            return Reply({"error": "API Key not known", "code": 2}, 401)

        with patch.object(settings, "OPENCELLID_API_KEY", "SECRETKEY"), \
                patch.object(sources.httpx, "get", fake_get), \
                patch.object(sources.httpx, "post", side_effect=RuntimeError("down")):
            found, _ = sources.load_towers(12.5, 76.9, 5, 5, True)
        self.assertEqual(found.tag, "demo")
        self.assertIn("rejected the API key", found.note)
        self.assertNotIn("SECRETKEY", found.note)
        self.assertLess(len(calls), 12)

    def test_unknown_village_never_uses_real_towers(self):
        with patch.object(sources.httpx, "post", side_effect=AssertionError("must not be called")):
            self.assertEqual(sources.load_towers(12.5, 76.9, 3, 5, False)[0].tag, "demo")

    def test_backup_map_server_is_used(self):
        good = Reply({"elements": [{"lat": 1, "lon": 2}]})
        for bad in (Reply({}, 504), Reply({"elements": [], "remark": "runtime error: Query timed out"})):
            with patch.object(sources.httpx, "post", side_effect=[bad, good]) as post, self.assertLogs("gramsetu.network"):
                self.assertEqual(len(sources.overpass("q")), 1)
            self.assertEqual(post.call_args.args[0], settings.OSM_OVERPASS_BACKUP_URL)

    def test_map_failure_gives_a_reason(self):
        with patch.object(sources.httpx, "post", side_effect=[Reply({}, 429)] * 2), \
                self.assertLogs("gramsetu.network"), self.assertRaisesRegex(sources.SourceError, "busy"):
            sources.overpass("q")

    def test_openstreetmap_ways_and_nodes(self):
        body = {"elements": [{"lat": 12.5, "lon": 76.9}, {"center": {"lat": 12.51, "lon": 76.9}}, {}]}
        with patch.object(sources.httpx, "post", lambda *a, **k: Reply(body)):
            found, _ = sources.load_towers(12.5, 76.9, 3, 5, True)
        self.assertEqual((found.tag, len(found.towers)), ("real", 2))

    def test_cloudflare_hours_are_converted_to_india_time(self):
        start = datetime(2026, 12, 16, tzinfo=timezone.utc)
        stamps = [(start + timedelta(hours=i)).isoformat().replace("+00:00", "Z") for i in range(168)]
        # Peak at 15:00 UTC, which is 20:30 in India
        values = ["10" if (start + timedelta(hours=i)).hour == 15 else "1" for i in range(168)]
        seen = []

        def fake_get(url, params, **_):
            seen.append(params)
            if url.endswith("geolocations"):
                return Reply({"result": {"geolocations": [
                    {"geoId": "1267701", "name": "Karnataka", "type": "ADM1"}]}})
            return Reply({"result": {"main": {"timestamps": stamps, "values": values}, "meta": {}}})

        with patch.object(settings, "CLOUDFLARE_API_TOKEN", "t"), patch.object(sources.httpx, "get", fake_get):
            trend = sources.load_trend("karnataka")
        self.assertEqual((trend.tag, trend.data.index(max(trend.data))), ("live", 20))
        self.assertAlmostEqual(sum(trend.data), 1)
        self.assertEqual(seen[-1]["geoId"], "1267701")


class TraiTests(unittest.TestCase):
    def setUp(self):
        trai.speed_cache = oskit.LRUCache(8, 60)

    def test_operator_rows_add_up_to_trai_totals(self):
        # Totals printed in Annexure II of TRAI Press Release 166/2026
        printed = {
            "Andhra Pradesh": 90176488, "Assam": 30237170, "Bihar": 109911972, "Delhi": 80825560,
            "Gujarat": 74483432, "Haryana": 27408978, "Himachal Pradesh": 9536536, "Jammu & Kashmir": 14463210,
            "Karnataka": 85969088, "Kerala": 43411615, "Madhya Pradesh": 88418385, "Maharashtra": 106067686,
            "North East": 13607738, "Odisha": 39602022, "Punjab": 36012307, "Rajasthan": 69737725,
            "Tamil Nadu": 82061779, "Uttar Pradesh": 113032199 + 67449999, "West Bengal": 59064020,
        }
        self.assertEqual({a: sum(r.values()) for a, r in trai._SUBSCRIBERS.items()}, printed)

    def test_every_area_has_figures(self):
        self.assertEqual(set(trai.AREAS), set(trai._USAGE))
        self.assertEqual(set(trai.AREAS), set(trai._SUBSCRIBERS))

    def test_states_map_to_service_areas(self):
        self.assertEqual(trai.service_area("Telangana"), "Andhra Pradesh")
        self.assertEqual(trai.service_area(" jammu & kashmir "), "Jammu & Kashmir")
        self.assertIsNone(trai.service_area("Atlantis"))

    def test_national_average_fills_gaps(self):
        self.assertEqual(trai.usage("Karnataka").national, ())
        self.assertEqual(trai.usage("Karnataka").call_minutes, 832)
        self.assertEqual(trai.usage("West Bengal").internet_per_100, traffic.INTERNET_PER_100)
        self.assertEqual(len(trai.usage("Atlantis").national), 3)

    def test_myspeed_summary(self):
        def row(operator, speed, **kw):
            return {"operator": operator, "technology": "4G", "download": "download", "speed_kbps": str(speed),
                    "signal_strength": "na", "lsa": "Karnataka", "month": "3", "year": "2025", **kw}

        rows = [row("JIO", 20000)] * 30 + [row("CELLONE", 4000)] * 30 + [row("AIRTEL", 9000)] * 5
        rows += [row("JIO", 1, lsa="Kerala"), row("JIO", 1, download="upload"), row("JIO", "bad"), {}]
        got = trai.summarise_tests(rows, "Karnataka")
        self.assertEqual(got, {"period": "Mar 2025", "rows": [
            {"operator": "Jio", "median_mbps": 20.0, "tests": 30},
            {"operator": "BSNL", "median_mbps": 4.0, "tests": 30}]})
        with patch.object(settings, "DATA_GOV_API_KEY", "k"), \
                patch.object(trai.httpx, "get", lambda *a, **k: Reply({"records": rows})):
            self.assertEqual(trai.measured_speeds("Karnataka")[0], got)

    def test_myspeed_errors_do_not_leak_the_key(self):
        def fail(*_a, **_k):
            raise RuntimeError("https://api.data.gov.in?api-key=SECRETKEY")

        with patch.object(settings, "DATA_GOV_API_KEY", "SECRETKEY"), patch.object(trai.httpx, "get", fail):
            speeds, note = trai.measured_speeds("Karnataka")
        self.assertIsNone(speeds)
        self.assertNotIn("SECRETKEY", note)


def place(lat, lon, kind="village", **tags):
    return {"lat": lat, "lon": lon, "tags": {"place": kind, **tags}}


class PeopleTests(unittest.TestCase):
    rows = service._sample_rows(12.5, 76.9, 4)
    per_point = 3.141592653589793 * 16 / sum(len(r) for r in rows)

    def test_map_data_is_parsed(self):
        got = people.parse([place(12.5, 76.9, population="4,200"), place(12.5, 76.9, "hamlet", population="many"),
                            {"center": {"lat": 1, "lon": 2}, "tags": {"shop": "tailor"}},
                            {"lat": 1, "lon": 2, "tags": {"amenity": "school"}}, {}])
        self.assertEqual([s.size for s in got.settlements], [4200, 300])
        self.assertEqual(got.shops, [(1.0, 2.0)])

    def test_nobody_is_lost_when_people_are_placed(self):
        spots = people.parse([place(12.5, 76.9, "town"), place(12.52, 76.9), place(12.48, 76.92)]).settlements
        for settlements, expected in ((spots, True), (spots[:2], False), ([], False)):
            rows, shaped = people.place_people(self.rows, 30000, settlements)
            self.assertEqual(shaped, expected)
            self.assertAlmostEqual(sum(p.people for r in rows for p in r), 30000, places=4)

    def test_even_spread_gives_no_false_winner(self):
        rows, _ = people.place_people(self.rows, 30000, [])
        centre = people.people_near(rows, 12.5, 76.9, self.per_point)
        edge = people.people_near(rows, *sources.offset(12.5, 76.9, 3.9, 0), self.per_point)
        self.assertAlmostEqual(centre, 30000 / 16, delta=1)
        self.assertAlmostEqual(edge, centre, delta=1)

    def test_potential_levels(self):
        self.assertEqual([people.potential(n, 100) for n in (125, 100, 74)], ["high", "medium", "low"])
        self.assertEqual(people.potential(0, 0), "low")


class PlaceTests(unittest.TestCase):
    def setUp(self):
        places.place_cache = oskit.LRUCache(8, 60)

    def locate(self, answers, block="Srirangapatna"):
        asked = []

        def get(_url, params, **_):
            asked.append(params["q"])
            hit = answers.get(params["q"].split(", India")[0])
            return Reply([{"lat": hit[0], "lon": hit[1]}] if hit else [])

        with patch.object(places.httpx, "get", get), patch.object(places.time, "sleep"):
            return places.locate("Karnataka", "Mandya", block, "Arakere"), asked

    def test_names_used_by_the_2011_census(self):
        for now, then in (("Bengaluru", "Bangalore"), ("Bengaluru Urban", "Bangalore"),
                          ("bengaluru rural", "Bangalore rural"), ("Bengaluru North", "Bangalore North"),
                          ("Mysuru", "Mysore"), ("Mandya", "Mandya"), ("", "")):
            self.assertEqual(places.census_name(now), then)

    def test_search_without_the_taluk(self):
        place, asked = self.locate({"Arakere, Mandya, Karnataka": ("12.4", "76.8")})
        self.assertEqual((place.lat, place.known, place.problem, len(asked)), (12.4, True, "", 2))

    def test_taluk_is_used_and_said_so(self):
        place, _ = self.locate({"Srirangapatna, Mandya, Karnataka": ("12.4", "76.7")})
        self.assertTrue(place.known)
        self.assertIn("shows Srirangapatna instead", place.problem)

    def test_not_found_gives_the_same_labelled_spot(self):
        first, asked = self.locate({}, block="")
        second, _ = self.locate({}, block="")
        self.assertEqual((first, len(asked)), (second, 1))
        self.assertFalse(first.known)
        self.assertIn("made-up", first.problem)

    def test_search_failure_is_reported(self):
        with patch.object(places.httpx, "get", side_effect=RuntimeError), self.assertLogs("gramsetu.network"):
            self.assertIn("did not respond", places.locate("Karnataka", "Mandya", "", "Arakere").problem)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        people.surroundings_cache = oskit.LRUCache(8, 60)
        sources.tower_cache = oskit.LRUCache(8, 60)

    def run_page(self, body=None, **kw):
        post = (lambda *a, **k: Reply(body)) if body else (lambda *a, **k: (_ for _ in ()).throw(RuntimeError()))
        with patch.object(service.market, "estimate_population", return_value=CENSUS), \
                patch.object(sources.httpx, "post", post), \
                patch.object(settings, "DATA_GOV_API_KEY", ""), \
                patch.object(settings, "OPENCELLID_API_KEY", ""), patch.object(settings, "CLOUDFLARE_API_TOKEN", ""):
            return service.analyse("Karnataka", "Mandya", "", "Arakere", 4, 12.5, 76.9, **kw)

    def test_everyone_is_counted_once(self):
        result = self.run_page()
        self.assertTrue(result["is_demo"])
        self.assertAlmostEqual(sum(result["coverage"].values()), 100, delta=0.2)
        self.assertEqual(result["how"]["mutex"]["people_counted"], CENSUS["population"])
        covered = CENSUS["population"] * (100 - result["coverage"]["none"]) / 100
        self.assertAlmostEqual(sum(t["people"] for t in result["towers"]), covered, delta=60)

    def test_made_up_population_is_flagged(self):
        self.assertTrue(self.run_page()["people"]["population_known"])
        with patch.dict(CENSUS, is_demo=True):
            self.assertFalse(self.run_page()["people"]["population_known"])

    def test_state_figures_drive_the_load(self):
        result = self.run_page()
        calls = sum(h["calls"] for h in result["hourly"])
        served = sum(t["people"] for t in result["towers"])
        expected = served * 0.7523 * 832 / traffic.DAYS_PER_MONTH / traffic.CALL_LENGTH_MIN
        self.assertAlmostEqual(calls / expected, 1, delta=0.02)
        self.assertEqual(result["trai"]["operators"][0]["operator"], "Airtel")

    def test_tower_beside_a_town_beats_one_in_fields(self):
        town, field = sources.offset(12.5, 76.9, 2, 0), sources.offset(12.5, 76.9, -3, 0)
        body = {"elements": [
            place(*town, "town"), place(*sources.offset(12.5, 76.9, 1, 2)), place(*sources.offset(12.5, 76.9, 1, -2)),
            {"lat": town[0], "lon": town[1], "tags": {"shop": "grocery"}}]}
        towers = {"elements": [{"lat": town[0], "lon": town[1]}, {"lat": field[0], "lon": field[1]}]}

        def post(_url, data, **_):
            return Reply(body if "place" in data["data"] else towers)

        with patch.object(service.market, "estimate_population", return_value=CENSUS), \
                patch.object(sources.httpx, "post", post), patch.object(settings, "DATA_GOV_API_KEY", ""), \
                patch.object(settings, "OPENCELLID_API_KEY", ""), patch.object(settings, "CLOUDFLARE_API_TOKEN", ""):
            result = service.analyse("Karnataka", "Mandya", "", "Arakere", 4, 12.5, 76.9)
        near = {round(t["latitude"], 3): t for t in result["towers"]}
        self.assertTrue(result["people"]["shaped"])
        self.assertEqual((near[round(town[0], 3)]["potential"], near[round(town[0], 3)]["shops_near"]), ("high", 1))
        self.assertEqual(near[round(field[0], 3)]["potential"], "low")

    def test_signature_round_trip(self):
        result = self.run_page()
        rows, value = result["signature"]["towers"], result["signature"]["value"]
        self.assertTrue(service.verify(rows, value))
        self.assertFalse(service.verify([{**rows[0], "people": rows[0]["people"] + 1}, *rows[1:]], value))

    def test_missing_towers_do_not_overload_the_mapped_one(self):
        result = self.run_page({"elements": [{"lat": 12.5, "lon": 76.9}]})
        self.assertFalse(result["is_demo"])
        self.assertEqual(result["expected_towers"], 17)
        self.assertEqual(result["map_share_pct"], 6)
        self.assertLess(result["towers"][0]["people"], 2000)

    def test_no_signal_at_the_centre(self):
        far = sources.offset(12.5, 76.9, 3.9, 0)
        with patch.dict(CENSUS, density_per_sqkm=1500):
            result = self.run_page({"elements": [{"lat": far[0], "lon": far[1]}]})
        self.assertIsNone(result["centre"]["tower"])
        self.assertEqual(result["insight"]["level"], "poor")



class VillageCellTests(unittest.TestCase):
    def test_every_village_is_loaded_and_makes_sense(self):
        rows = village_cells.load()["villages"]
        self.assertEqual(len(rows), 1391)
        self.assertEqual(len({r["taluk"] for r in rows}), 7)
        for r in rows:
            self.assertTrue(0 <= r["cells_1km"] <= r["cells_3km"] <= r["cells_5km"], r)
            self.assertEqual(r["networks_5km"] == 0, r["cells_5km"] == 0, r)
            self.assertTrue(12.1 < r["latitude"] < 13.1 and 76.3 < r["longitude"] < 77.4, r)

    def test_known_village(self):
        found = [r for r in village_cells.load()["villages"] if r["village"] == "Arakere" and r["taluk"] == "Shrirangapattana"]
        self.assertEqual([(r["people_1km"], r["cells_3km"], r["cells_5km"]) for r in found], [(875, 0, 2)])


if __name__ == "__main__":
    unittest.main()
