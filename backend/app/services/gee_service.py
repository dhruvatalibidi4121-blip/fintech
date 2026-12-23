"""Google Earth Engine integration for GRAM-SETU AI.

Server-side only. Credentials are read from environment variables (or the
Application Default Credentials / `earthengine authenticate` store) and are
never returned by the API.

Datasets used (validated against the Earth Engine Data Catalog):
  * Population : JRC/GHSL/P2023A/GHS_POP/2020, band ``population_count``,
                 100 m, persons per cell -> sum within a buffer.
  * Built-up   : JRC/GHSL/P2023A/GHS_BUILT_S/2020, band ``built_surface``,
                 100 m, m^2 per cell -> sum within a buffer.
  * Vegetation : COPERNICUS/S2_SR_HARMONIZED, NDVI = (B8 - B4) / (B8 + B4).
  * Land cover : ESA/WorldCover/v200, band ``Map`` (10 m, 11 classes).

Every function returns structured JSON with a status, dataset metadata and
the method used. If Earth Engine is not configured/authenticated, the result
says so explicitly instead of returning a fabricated estimate.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings

logger = logging.getLogger("gram-setu.gee")

POPULATION_DATASET = "JRC/GHSL/P2023A/GHS_POP/2020"
POPULATION_BAND = "population_count"

BUILT_UP_DATASET = "JRC/GHSL/P2023A/GHS_BUILT_S/2020"
BUILT_UP_BAND = "built_surface"

SENTINEL2_DATASET = "COPERNICUS/S2_SR_HARMONIZED"
LAND_COVER_DATASET = "ESA/WorldCover/v200"
LAND_COVER_BAND = "Map"

ALLOWED_RADII_KM = (2.0, 5.0, 10.0)

LAND_COVER_CLASSES: dict[int, str] = {
    10: "Tree cover",
    20: "Shrubland",
    30: "Grassland",
    40: "Cropland",
    50: "Built-up",
    60: "Bare / sparse vegetation",
    70: "Snow and ice",
    80: "Permanent water bodies",
    90: "Herbaceous wetland",
    95: "Mangroves",
    100: "Moss and lichen",
}


class GEEError(RuntimeError):
    """Base error for Earth Engine integration."""


class GEEConfigurationError(GEEError):
    """Earth Engine is disabled or missing required configuration."""


class GEEAuthenticationError(GEEError):
    """Earth Engine credentials are missing, invalid or lack access."""


class GEEComputationError(GEEError):
    """Earth Engine accepted the request but the computation failed."""


_ee: Any = None
_init_lock = threading.Lock()
_initialized = False
_initialized_project = ""

_cache: dict[tuple[float, float, float], tuple[float, dict]] = {}
_cache_lock = threading.Lock()


def _load_ee():
    global _ee
    if _ee is None:
        try:
            import ee  # imported lazily so the API boots without the SDK
        except ImportError as exc:  # pragma: no cover - dependency issue
            raise GEEConfigurationError(
                "earthengine-api is not installed on the server. "
                "Run `pip install earthengine-api` and restart the backend."
            ) from exc
        _ee = ee
    return _ee


def _map_exception(exc: Exception, stage: str) -> GEEError:
    text = str(exc).lower()
    if any(
        token in text
        for token in (
            "not been used",
            "has not been used",
            "api is not enabled",
            "service_disabled",
            "service disabled",
            "project is not registered",
            "not registered for earth engine",
        )
    ):
        return GEEConfigurationError(
            "Earth Engine is not enabled for the configured Google Cloud project. "
            "Enable the Earth Engine API and register the project at "
            "https://console.cloud.google.com/earth-engine."
        )
    if any(
        token in text
        for token in (
            "please authorize",
            "not authenticated",
            "authentication credential",
            "missing required authentication",
            "expected oauth",
            "login cookie",
            "could not automatically determine credentials",
            "default credentials",
            "invalid_grant",
            "permission_denied",
            "permission denied",
            "not authorized",
            "does not have access",
            "forbidden",
            "service account",
            "credentials",
            "unauthenticated",
        )
    ):
        return GEEAuthenticationError(
            "Earth Engine authentication failed. Configure a service account key "
            "or run `earthengine authenticate` on the server, then restart the backend."
        )
    return GEEComputationError(
        f"Earth Engine {stage} failed. Check the backend logs for details."
    )


def initialize(force: bool = False) -> None:
    """Initialise Earth Engine once per process using server-side credentials."""
    global _initialized, _initialized_project
    if _initialized and not force:
        return

    with _init_lock:
        if _initialized and not force:
            return
        if not settings.GEE_ENABLED:
            raise GEEConfigurationError(
                "Google Earth Engine is disabled. Set GEE_ENABLED=true and configure "
                "GEE_PROJECT plus service-account credentials (see backend/.env.example)."
            )

        ee = _load_ee()
        email = (settings.GEE_SERVICE_ACCOUNT_EMAIL or "").strip()
        key_file = (settings.GEE_SERVICE_ACCOUNT_KEY_FILE or "").strip()
        key_data = (settings.GEE_SERVICE_ACCOUNT_KEY_JSON or "").strip()
        project = (settings.GEE_PROJECT or "").strip() or None

        credentials = None
        auth_mode = "ambient credentials"
        try:
            if email:
                if key_file:
                    path = Path(key_file).expanduser()
                    if not path.exists():
                        raise GEEConfigurationError(
                            "GEE_SERVICE_ACCOUNT_KEY_FILE does not exist on the server."
                        )
                    credentials = ee.ServiceAccountCredentials(email, key_file=str(path))
                elif key_data:
                    credentials = ee.ServiceAccountCredentials(email, key_data=key_data)
                else:
                    raise GEEConfigurationError(
                        "Set GEE_SERVICE_ACCOUNT_KEY_FILE or "
                        "GEE_SERVICE_ACCOUNT_KEY_JSON for the service account."
                    )
                auth_mode = "service account"

            if project:
                ee.Initialize(credentials=credentials, project=project)
            else:
                ee.Initialize(credentials=credentials)

            _initialized = True
            _initialized_project = project or ""
            logger.info(
                "Earth Engine initialised (auth=%s, project=%s)",
                auth_mode,
                project or "default",
            )
        except GEEError:
            raise
        except Exception as exc:  # noqa: BLE001 - classification handled below
            logger.error(
                "Earth Engine initialisation failed: %s: %s",
                type(exc).__name__,
                str(exc)[:400],
            )
            raise _map_exception(exc, "initialisation") from exc


def status() -> dict:
    """Report configuration/initialisation state without performing a request."""
    configured = bool(settings.GEE_ENABLED)
    project = (settings.GEE_PROJECT or "").strip()
    has_service_account = bool(
        (settings.GEE_SERVICE_ACCOUNT_EMAIL or "").strip()
        and (
            (settings.GEE_SERVICE_ACCOUNT_KEY_FILE or "").strip()
            or (settings.GEE_SERVICE_ACCOUNT_KEY_JSON or "").strip()
        )
    )
    state = "ready" if _initialized else ("configured" if configured else "not_configured")
    return {
        "enabled": configured,
        "initialized": _initialized,
        "state": state,
        "project": project or None,
        "authentication": (
            "service_account"
            if has_service_account
            else "ambient_or_stored_credentials"
        ),
        "datasets": {
            "population": POPULATION_DATASET,
            "built_up": BUILT_UP_DATASET,
            "vegetation": SENTINEL2_DATASET,
            "land_cover": LAND_COVER_DATASET,
        },
    }


def _dataset_metadata(dataset_id: str, band: str | None, **extra: Any) -> dict:
    base = {
        "id": dataset_id,
        "band": band,
        "provider": "Google Earth Engine data catalog",
        "validated_at_runtime": False,
    }
    base.update(extra)
    return base


def population_dataset_info() -> dict:
    return _dataset_metadata(
        POPULATION_DATASET,
        POPULATION_BAND,
        name="GHSL Global population surfaces (P2023A)",
        producer="European Commission Joint Research Centre (JRC)",
        epoch=2020,
        native_resolution_m=100,
        units="persons per 100 m cell",
        aggregation="Sum of population_count cells within the analysis buffer",
        license="European Commission Reuse and Copyright Notice",
        citation="GHS-POP R2023A (JRC), DOI 10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE",
    )


def _circle_area_sq_km(radius_km: float) -> float:
    """Spherical-cap area of a geodesic circle (used when EE is unavailable)."""
    earth_radius_km = 6371.0088
    return 2 * math.pi * earth_radius_km**2 * (
        1 - math.cos(radius_km / earth_radius_km)
    )


def validate_radius(radius_km: float) -> float:
    try:
        value = float(radius_km)
    except (TypeError, ValueError) as exc:
        raise ValueError("radius must be a number") from exc
    if not any(abs(value - allowed) < 1e-9 for allowed in ALLOWED_RADII_KM):
        raise ValueError("radius must be one of 2, 5 or 10 km")
    return value


def _validate_coordinates(latitude: float, longitude: float) -> tuple[float, float]:
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError) as exc:
        raise ValueError("latitude and longitude must be numbers") from exc
    if not -90 <= lat <= 90:
        raise ValueError("latitude must be between -90 and 90")
    if not -180 <= lon <= 180:
        raise ValueError("longitude must be between -180 and 180")
    return lat, lon


def _buffer(ee, lat: float, lon: float, radius_km: float):
    return ee.Geometry.Point([lon, lat]).buffer(radius_km * 1000)


def _area_sq_km(ee, geometry) -> float:
    return float(geometry.area(1).divide(1_000_000).getInfo())


def _ok_population_response(
    lat: float,
    lon: float,
    radius_km: float,
    area_sq_km: float,
    population: float,
    scale_m: float,
    dataset: dict,
    cached: bool,
) -> dict:
    density = population / area_sq_km if area_sq_km > 0 else None
    return {
        "status": "ok",
        "message": "Population computed from Google Earth Engine GHSL data.",
        "coordinates": {"latitude": lat, "longitude": lon},
        "radius_km": radius_km,
        "area_sq_km": round(area_sq_km, 3),
        "population": int(round(population)),
        "population_density_per_sq_km": round(density, 1) if density is not None else None,
        "statistics": {
            "total_population": round(population, 3),
            "area_sq_km": round(area_sq_km, 3),
            "density_per_sq_km": round(density, 2) if density is not None else None,
            "aggregation": "sum",
            "native_resolution_m": scale_m,
            "cell_count_approx": int(round(area_sq_km * 1_000_000 / (scale_m**2)))
            if scale_m
            else None,
        },
        "dataset": dataset,
        "analysis": {
            "engine": "Google Earth Engine",
            "project": _initialized_project or None,
            "computed_at": datetime.now(timezone.utc).isoformat(),
            "cached": cached,
            "method": (
                "GHSL P2023A population_count summed inside a geodesic buffer "
                f"of {radius_km:g} km at native 100 m resolution."
            ),
        },
    }


def _status_response(
    status_value: str,
    message: str,
    lat: float,
    lon: float,
    radius_km: float,
    dataset: dict,
) -> dict:
    area = _circle_area_sq_km(radius_km)
    return {
        "status": status_value,
        "message": message,
        "coordinates": {"latitude": lat, "longitude": lon},
        "radius_km": radius_km,
        "area_sq_km": round(area, 3),
        "population": None,
        "population_density_per_sq_km": None,
        "statistics": None,
        "dataset": dataset,
        "analysis": {
            "engine": "Google Earth Engine",
            "project": (settings.GEE_PROJECT or "").strip() or None,
            "computed_at": None,
            "cached": False,
            "method": None,
        },
    }


def population_analysis(
    latitude: float, longitude: float, radius_km: float, refresh: bool = False
) -> dict:
    """Estimate population inside a geodesic buffer using GHSL P2023A 2020."""
    lat, lon = _validate_coordinates(latitude, longitude)
    radius = validate_radius(radius_km)
    dataset = population_dataset_info()

    if not settings.GEE_ENABLED:
        return _status_response(
            "not_configured",
            "Google Earth Engine is not enabled on this server. Set GEE_ENABLED=true "
            "and configure GEE_PROJECT plus credentials (see backend/.env.example).",
            lat,
            lon,
            radius,
            dataset,
        )

    cache_key = (round(lat, 5), round(lon, 5), radius)
    now = time.monotonic()
    if settings.GEE_POPULATION_CACHE_SECONDS > 0 and not refresh:
        with _cache_lock:
            cached = _cache.get(cache_key)
        if cached and cached[0] > now:
            result = dict(cached[1])
            result["analysis"] = {**result.get("analysis", {}), "cached": True}
            return result

    try:
        ee = _load_ee()
        initialize()
        image = ee.Image(POPULATION_DATASET)
        bands = image.bandNames().getInfo()
        if POPULATION_BAND not in bands:
            raise GEEComputationError(
                f"Expected band '{POPULATION_BAND}' was not found in {POPULATION_DATASET}."
            )
        band = image.select(POPULATION_BAND)
        scale_m = float(band.projection().nominalScale().getInfo())
        dataset.update(
            {
                "validated_at_runtime": True,
                "available_bands": bands,
                "native_resolution_m": scale_m,
            }
        )

        geometry = _buffer(ee, lat, lon, radius)
        area_sq_km = _area_sq_km(ee, geometry)
        reduced = band.reduceRegion(
            reducer=ee.Reducer.sum(),
            geometry=geometry,
            scale=scale_m,
            maxPixels=settings.GEE_MAX_PIXELS,
            bestEffort=True,
            tileScale=2,
        ).getInfo()
        raw = (reduced or {}).get(POPULATION_BAND)
        if raw is None:
            result = _status_response(
                "no_data",
                "Earth Engine returned no population value for this catchment "
                "(the area may be outside the dataset coverage).",
                lat,
                lon,
                radius,
                dataset,
            )
            result["area_sq_km"] = round(area_sq_km, 3)
            return result

        result = _ok_population_response(
            lat, lon, radius, area_sq_km, float(raw), scale_m, dataset, cached=False
        )
        if settings.GEE_POPULATION_CACHE_SECONDS > 0:
            with _cache_lock:
                _cache[cache_key] = (
                    now + settings.GEE_POPULATION_CACHE_SECONDS,
                    result,
                )
        return result
    except (GEEConfigurationError, GEEAuthenticationError, GEEComputationError):
        raise
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Earth Engine population request failed: %s: %s",
            type(exc).__name__,
            str(exc)[:400],
        )
        raise _map_exception(exc, "population analysis") from exc


def population_status_response(
    latitude: float, longitude: float, radius_km: float, refresh: bool = False
) -> dict:
    """Call ``population_analysis`` but convert known errors into status JSON."""
    try:
        return population_analysis(latitude, longitude, radius_km, refresh=refresh)
    except ValueError:
        raise
    except GEEError as exc:
        lat, lon = _validate_coordinates(latitude, longitude)
        radius = validate_radius(radius_km)
        state = (
            "not_configured"
            if isinstance(exc, GEEConfigurationError)
            else "authentication_failed"
            if isinstance(exc, GEEAuthenticationError)
            else "error"
        )
        return _status_response(
            state, str(exc), lat, lon, radius, population_dataset_info()
        )


def population_density(
    latitude: float, longitude: float, radius_km: float, refresh: bool = False
) -> dict:
    """Reusable density helper derived from the population analysis."""
    result = population_analysis(latitude, longitude, radius_km, refresh=refresh)
    return {
        "status": result["status"],
        "radius_km": result["radius_km"],
        "area_sq_km": result["area_sq_km"],
        "population": result["population"],
        "density_per_sq_km": result["population_density_per_sq_km"],
        "dataset": result["dataset"],
        "analysis": result["analysis"],
    }


def built_up_analysis(latitude: float, longitude: float, radius_km: float) -> dict:
    """Built-up surface area from GHSL GHS_BUILT_S 2020 (m^2 -> km^2)."""
    lat, lon = _validate_coordinates(latitude, longitude)
    radius = validate_radius(radius_km)
    dataset = _dataset_metadata(
        BUILT_UP_DATASET,
        BUILT_UP_BAND,
        name="GHSL Global built-up surface (P2023A)",
        producer="European Commission Joint Research Centre (JRC)",
        epoch=2020,
        native_resolution_m=100,
        units="m^2 per 100 m cell",
        aggregation="Sum of built_surface cells within the analysis buffer",
    )
    if not settings.GEE_ENABLED:
        return {
            "status": "not_configured",
            "message": "Google Earth Engine is not enabled on this server.",
            "coordinates": {"latitude": lat, "longitude": lon},
            "radius_km": radius,
            "built_up_area_sq_km": None,
            "built_up_fraction": None,
            "dataset": dataset,
            "analysis": status(),
        }
    try:
        ee = _load_ee()
        initialize()
        image = ee.Image(BUILT_UP_DATASET)
        bands = image.bandNames().getInfo()
        if BUILT_UP_BAND not in bands:
            raise GEEComputationError(
                f"Expected band '{BUILT_UP_BAND}' was not found in {BUILT_UP_DATASET}."
            )
        band = image.select(BUILT_UP_BAND)
        scale_m = float(band.projection().nominalScale().getInfo())
        geometry = _buffer(ee, lat, lon, radius)
        area_sq_km = _area_sq_km(ee, geometry)
        reduced = band.reduceRegion(
            reducer=ee.Reducer.sum(),
            geometry=geometry,
            scale=scale_m,
            maxPixels=settings.GEE_MAX_PIXELS,
            bestEffort=True,
            tileScale=2,
        ).getInfo()
        raw = (reduced or {}).get(BUILT_UP_BAND)
        if raw is None:
            return {
                "status": "no_data",
                "message": "No built-up surface value returned for this catchment.",
                "coordinates": {"latitude": lat, "longitude": lon},
                "radius_km": radius,
                "built_up_area_sq_km": None,
                "built_up_fraction": None,
                "dataset": {**dataset, "validated_at_runtime": True},
                "analysis": {"engine": "Google Earth Engine"},
            }
        built_sq_km = float(raw) / 1_000_000
        dataset.update(
            {
                "validated_at_runtime": True,
                "available_bands": bands,
                "native_resolution_m": scale_m,
            }
        )
        return {
            "status": "ok",
            "message": "Built-up surface computed from Google Earth Engine GHSL data.",
            "coordinates": {"latitude": lat, "longitude": lon},
            "radius_km": radius,
            "area_sq_km": round(area_sq_km, 3),
            "built_up_area_sq_km": round(built_sq_km, 3),
            "built_up_fraction": round(built_sq_km / area_sq_km, 4)
            if area_sq_km > 0
            else None,
            "dataset": dataset,
            "analysis": {
                "engine": "Google Earth Engine",
                "project": _initialized_project or None,
                "computed_at": datetime.now(timezone.utc).isoformat(),
                "method": "Sum of built_surface (m^2) divided by 1,000,000.",
            },
        }
    except GEEError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Earth Engine built-up request failed: %s: %s",
            type(exc).__name__,
            str(exc)[:400],
        )
        raise _map_exception(exc, "built-up analysis") from exc


def sentinel2_ndvi(
    latitude: float, longitude: float, radius_km: float, lookback_days: int = 180
) -> dict:
    """Median Sentinel-2 NDVI statistics for the last ``lookback_days``."""
    lat, lon = _validate_coordinates(latitude, longitude)
    radius = validate_radius(radius_km)
    dataset = _dataset_metadata(
        SENTINEL2_DATASET,
        "B8 (NIR), B4 (Red), SCL",
        name="Sentinel-2 Surface Reflectance (Harmonized)",
        producer="Copernicus / ESA",
        native_resolution_m=10,
        units="NDVI (unitless, -1 to 1)",
        aggregation="Mean/min/max of a cloud-filtered median composite",
    )
    if not settings.GEE_ENABLED:
        return {
            "status": "not_configured",
            "message": "Google Earth Engine is not enabled on this server.",
            "coordinates": {"latitude": lat, "longitude": lon},
            "radius_km": radius,
            "ndvi": None,
            "dataset": dataset,
            "analysis": status(),
        }
    try:
        ee = _load_ee()
        initialize()
        geometry = _buffer(ee, lat, lon, radius)
        end = ee.Date(datetime.now(timezone.utc).date().isoformat())
        start = end.advance(-max(30, lookback_days), "day")
        collection = (
            ee.ImageCollection(SENTINEL2_DATASET)
            .filterBounds(geometry)
            .filterDate(start, end)
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
            .sort("CLOUDY_PIXEL_PERCENTAGE")
            .limit(40)
        )
        scene_count = int(collection.size().getInfo())
        if scene_count == 0:
            return {
                "status": "no_data",
                "message": "No low-cloud Sentinel-2 scenes found in the lookback window.",
                "coordinates": {"latitude": lat, "longitude": lon},
                "radius_km": radius,
                "ndvi": None,
                "dataset": dataset,
                "analysis": {"engine": "Google Earth Engine"},
            }
        composite = collection.median()
        ndvi = composite.normalizedDifference(["B8", "B4"]).rename("NDVI")
        stats = ndvi.reduceRegion(
            reducer=ee.Reducer.mean().combine(ee.Reducer.minMax(), None, True),
            geometry=geometry,
            scale=30,
            maxPixels=settings.GEE_MAX_PIXELS,
            bestEffort=True,
            tileScale=2,
        ).getInfo()
        mean = stats.get("NDVI_mean")
        return {
            "status": "ok" if mean is not None else "no_data",
            "message": "Sentinel-2 NDVI computed from a cloud-filtered median composite.",
            "coordinates": {"latitude": lat, "longitude": lon},
            "radius_km": radius,
            "ndvi": {
                "mean": round(float(mean), 4) if mean is not None else None,
                "min": stats.get("NDVI_min"),
                "max": stats.get("NDVI_max"),
                "scenes_used": scene_count,
                "lookback_days": max(30, lookback_days),
                "interpretation": _ndvi_label(mean),
            },
            "dataset": dataset,
            "analysis": {
                "engine": "Google Earth Engine",
                "project": _initialized_project or None,
                "computed_at": datetime.now(timezone.utc).isoformat(),
                "method": (
                    "Median composite of up to 40 low-cloud Sentinel-2 scenes; "
                    "NDVI = (B8 - B4) / (B8 + B4)."
                ),
            },
        }
    except GEEError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Earth Engine NDVI request failed: %s: %s",
            type(exc).__name__,
            str(exc)[:400],
        )
        raise _map_exception(exc, "NDVI analysis") from exc


def _ndvi_label(value: Any) -> str | None:
    if value is None:
        return None
    score = float(value)
    if score < 0:
        return "Water or non-vegetated surface"
    if score < 0.2:
        return "Sparse vegetation"
    if score < 0.4:
        return "Moderate vegetation"
    if score < 0.6:
        return "Healthy vegetation"
    return "Dense vegetation"


def land_use_analysis(latitude: float, longitude: float, radius_km: float) -> dict:
    """Land-cover composition from ESA WorldCover 2021 (10 m)."""
    lat, lon = _validate_coordinates(latitude, longitude)
    radius = validate_radius(radius_km)
    dataset = _dataset_metadata(
        LAND_COVER_DATASET,
        LAND_COVER_BAND,
        name="ESA WorldCover 2021 v200",
        producer="ESA WorldCover Consortium",
        epoch=2021,
        native_resolution_m=10,
        units="11 land-cover classes",
        aggregation="Pixel frequency histogram at 100 m analysis scale",
    )
    if not settings.GEE_ENABLED:
        return {
            "status": "not_configured",
            "message": "Google Earth Engine is not enabled on this server.",
            "coordinates": {"latitude": lat, "longitude": lon},
            "radius_km": radius,
            "land_use": None,
            "dataset": dataset,
            "analysis": status(),
        }
    try:
        ee = _load_ee()
        initialize()
        image = ee.ImageCollection(LAND_COVER_DATASET).first().select(LAND_COVER_BAND)
        geometry = _buffer(ee, lat, lon, radius)
        histogram = image.reduceRegion(
            reducer=ee.Reducer.frequencyHistogram(),
            geometry=geometry,
            scale=100,
            maxPixels=settings.GEE_MAX_PIXELS,
            bestEffort=True,
            tileScale=2,
        ).getInfo()
        raw = (histogram or {}).get(LAND_COVER_BAND) or {}
        total = sum(float(v) for v in raw.values()) or 0
        classes = []
        for code, count in sorted(raw.items(), key=lambda item: float(item[1]), reverse=True):
            code_int = int(float(code))
            classes.append(
                {
                    "code": code_int,
                    "class": LAND_COVER_CLASSES.get(code_int, "Unknown"),
                    "pixels": int(float(count)),
                    "percent": round(100 * float(count) / total, 2) if total else None,
                }
            )
        return {
            "status": "ok" if classes else "no_data",
            "message": "Land-cover composition computed from ESA WorldCover 2021.",
            "coordinates": {"latitude": lat, "longitude": lon},
            "radius_km": radius,
            "land_use": {
                "classes": classes,
                "analysis_scale_m": 100,
            },
            "dataset": dataset,
            "analysis": {
                "engine": "Google Earth Engine",
                "project": _initialized_project or None,
                "computed_at": datetime.now(timezone.utc).isoformat(),
                "method": (
                    "ESA WorldCover 2021 Map band reduced with a frequency histogram "
                    "at 100 m analysis scale."
                ),
            },
        }
    except GEEError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Earth Engine land-use request failed: %s: %s",
            type(exc).__name__,
            str(exc)[:400],
        )
        raise _map_exception(exc, "land-use analysis") from exc


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()
