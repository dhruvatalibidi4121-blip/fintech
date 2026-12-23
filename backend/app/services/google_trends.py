"""Server-side Google Trends access for regional *relative* search interest.

Google Trends does not publish an official public API. This module uses the
community ``pytrends`` client and treats every value as a relative index
(0-100), never as an absolute search volume or customer count. Results are
cached and all failures are returned as explicit integration statuses.
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from statistics import mean
from typing import Any

from app.core.config import settings
from app.services.demand_taxonomy import category_by_slug

logger = logging.getLogger("gram-setu.google-trends")

_CACHE: dict[tuple[str, str, str, bool], tuple[float, dict]] = {}
_CACHE_LOCK = threading.Lock()

# ISO 3166-2:IN codes accepted by Google Trends for state-level time series.
_STATE_GEO: dict[str, str] = {
    "andhra pradesh": "IN-AP",
    "arunachal pradesh": "IN-AR",
    "assam": "IN-AS",
    "bihar": "IN-BR",
    "chhattisgarh": "IN-CT",
    "goa": "IN-GA",
    "gujarat": "IN-GJ",
    "haryana": "IN-HR",
    "himachal pradesh": "IN-HP",
    "jharkhand": "IN-JH",
    "karnataka": "IN-KA",
    "kerala": "IN-KL",
    "madhya pradesh": "IN-MP",
    "maharashtra": "IN-MH",
    "manipur": "IN-MN",
    "meghalaya": "IN-ML",
    "mizoram": "IN-MZ",
    "nagaland": "IN-NL",
    "odisha": "IN-OD",
    "orissa": "IN-OD",
    "punjab": "IN-PB",
    "rajasthan": "IN-RJ",
    "sikkim": "IN-SK",
    "tamil nadu": "IN-TN",
    "telangana": "IN-TS",
    "tripura": "IN-TR",
    "uttar pradesh": "IN-UP",
    "uttarakhand": "IN-UK",
    "uttaranchal": "IN-UK",
    "west bengal": "IN-WB",
    "andaman and nicobar islands": "IN-AN",
    "chandigarh": "IN-CH",
    "dadra and nagar haveli and daman and diu": "IN-DH",
    "delhi": "IN-DL",
    "jammu and kashmir": "IN-JK",
    "ladakh": "IN-LA",
    "lakshadweep": "IN-LD",
    "puducherry": "IN-PY",
    "pondicherry": "IN-PY",
}


def _normalise_state(value: str | None) -> str:
    return " ".join((value or "").lower().replace("&", "and").split())


def state_geo_code(state: str | None) -> str | None:
    return _STATE_GEO.get(_normalise_state(state))


def _load_pytrends():
    try:
        from pytrends.request import TrendReq  # imported lazily
    except ImportError as exc:  # pragma: no cover - dependency issue
        raise TrendsUnavailable(
            "pytrends is not installed on the server. Run `pip install pytrends`."
        ) from exc
    return TrendReq


class TrendsError(RuntimeError):
    pass


class TrendsDisabled(TrendsError):
    pass


class TrendsUnavailable(TrendsError):
    pass


def _classify_error(exc: Exception) -> tuple[str, str]:
    text = str(exc).lower()
    if "429" in text or "too many requests" in text or "rate" in text:
        return (
            "rate_limited",
            "Google Trends rate-limited this request. Cached or older data may be "
            "shown; try again later.",
        )
    if "quota" in text or "limit" in text:
        return "rate_limited", "Google Trends quota/limit reached. Try again later."
    if "timed out" in text or "timeout" in text:
        return "unavailable", "Google Trends timed out. Try again later."
    if "parse" in text or "response" in text or "json" in text:
        return (
            "unavailable",
            "Google Trends returned an unexpected response. It is an unofficial, "
            "rate-limited source; try again later.",
        )
    return "unavailable", "Google Trends is temporarily unavailable."


def _empty(status: str, message: str, **extra: Any) -> dict:
    base = {
        "status": status,
        "message": message,
        "source": "Google Trends",
        "relative_interest": [],
        "monthly_relative_interest": [],
        "direction": None,
        "change_pct": None,
        "state_relative_interest": None,
        "state_rank": None,
        "keyword": None,
        "geo": None,
        "geo_label": None,
        "timeframe": None,
        "related_queries": {"top": [], "rising": []},
        "note": (
            "Google Trends reports relative interest (0-100), not absolute search "
            "volumes or customer counts."
        ),
    }
    base.update(extra)
    return base


def _trend_direction(values: list[float]) -> tuple[str | None, float | None]:
    if len(values) < 6:
        return None, None
    recent = mean(values[-3:])
    previous = mean(values[-6:-3])
    if previous <= 0:
        return None, None
    change = round((recent / previous - 1) * 100, 1)
    if change >= 10:
        return "rising", change
    if change <= -10:
        return "falling", change
    return "stable", change


def _records_from_frame(frame, keyword: str) -> list[dict]:
    if frame is None or getattr(frame, "empty", True):
        return []
    try:
        series = frame[keyword]
    except Exception:  # noqa: BLE001
        return []
    out: list[dict] = []
    for index, value in series.items():
        try:
            out.append(
                {
                    "date": index.date().isoformat()
                    if hasattr(index, "date")
                    else str(index),
                    "interest": int(round(float(value))),
                }
            )
        except (TypeError, ValueError):
            continue
    return out


def _monthly_series(records: list[dict]) -> list[dict]:
    if not records:
        return []
    buckets: dict[str, list[int]] = {}
    for row in records:
        month = str(row["date"])[:7]
        buckets.setdefault(month, []).append(int(row["interest"]))
    return [
        {"month": month, "interest": int(round(mean(values)))}
        for month, values in sorted(buckets.items())
    ]


def _related_rows(frame, limit: int = 5) -> list[dict]:
    if frame is None or getattr(frame, "empty", True):
        return []
    out: list[dict] = []
    for _, row in frame.head(limit).iterrows():
        try:
            out.append(
                {
                    "query": str(row.get("query", "")).strip(),
                    "value": int(round(float(row.get("value", 0)))),
                }
            )
        except (TypeError, ValueError):
            continue
    return [row for row in out if row["query"]]


def fetch_category_trends(
    category_slug: str,
    state: str = "",
    timeframe: str = "today 12-m",
    include_related: bool = True,
    refresh: bool = False,
) -> dict:
    """Return relative interest for one category and one Indian state.

    ``geo`` is a state code when the state can be mapped, otherwise India. The
    payload explicitly says that these are relative values, not volumes.
    """
    category = category_by_slug(category_slug)
    if not category:
        raise ValueError("Unknown business category.")
    if not settings.GOOGLE_TRENDS_ENABLED:
        return _empty(
            "disabled",
            "Google Trends is disabled on this server. Set GOOGLE_TRENDS_ENABLED=true.",
            keyword=category["trend_keyword"],
        )

    state_code = state_geo_code(state)
    geo = state_code or "IN"
    geo_label = state.strip() if state_code else "India"
    keyword = category["trend_keyword"]
    cache_key = (category_slug, geo, timeframe, bool(include_related))
    now = time.monotonic()
    if settings.GOOGLE_TRENDS_CACHE_SECONDS > 0 and not refresh:
        with _CACHE_LOCK:
            cached = _CACHE.get(cache_key)
        if cached and cached[0] > now:
            result = dict(cached[1])
            result["cached"] = True
            return result

    try:
        TrendReq = _load_pytrends()
        client = TrendReq(
            hl="en-IN",
            tz=330,
            timeout=(8.0, max(10.0, float(settings.GOOGLE_TRENDS_TIMEOUT_SECONDS))),
        )
        client.build_payload([keyword], geo=geo, timeframe=timeframe)
        frame = client.interest_over_time()
        if "isPartial" in getattr(frame, "columns", []):
            complete = frame[frame["isPartial"] == False]  # noqa: E712
            frame = complete if not complete.empty else frame
        records = _records_from_frame(frame, keyword)
        monthly = _monthly_series(records)
        values = [float(row["interest"]) for row in monthly]
        direction, change_pct = _trend_direction(values)

        state_index = None
        state_rank = None
        if geo == "IN" and state:
            try:
                region_frame = client.interest_by_region(
                    resolution="REGION", inc_low_vol=True, inc_geo_code=False
                )
                target = _normalise_state(state)
                ranked: list[tuple[str, float]] = []
                for name, row in region_frame.iterrows():
                    try:
                        value = float(row[keyword])
                    except (KeyError, TypeError, ValueError):
                        continue
                    ranked.append((str(name), value))
                    if _normalise_state(str(name)) == target:
                        state_index = int(round(value))
                ranked.sort(key=lambda item: item[1], reverse=True)
                for position, (name, _) in enumerate(ranked, start=1):
                    if _normalise_state(name) == target:
                        state_rank = position
                        break
            except Exception as exc:  # noqa: BLE001 - region data is optional
                logger.info("Google Trends region lookup failed: %s", str(exc)[:200])

        related = {"top": [], "rising": []}
        if include_related:
            try:
                data = client.related_queries().get(keyword, {}) or {}
                related = {
                    "top": _related_rows(data.get("top")),
                    "rising": _related_rows(data.get("rising")),
                }
            except Exception as exc:  # noqa: BLE001 - optional
                logger.info("Google Trends related queries failed: %s", str(exc)[:200])

        result = {
            "status": "ok",
            "message": "Google Trends relative interest loaded.",
            "source": "Google Trends (unofficial, live query)",
            "keyword": keyword,
            "geo": geo,
            "geo_label": geo_label,
            "timeframe": timeframe,
            "cached": False,
            "relative_interest": records,
            "monthly_relative_interest": monthly,
            "direction": direction,
            "change_pct": change_pct,
            "state_relative_interest": state_index,
            "state_rank": state_rank,
            "related_queries": related,
            "note": (
                "Google Trends values are relative interest (0-100) for the "
                "selected keyword and geography. They are not search volumes, "
                "customer counts or local village statistics."
            ),
        }
        if settings.GOOGLE_TRENDS_CACHE_SECONDS > 0:
            with _CACHE_LOCK:
                _CACHE[cache_key] = (
                    now + settings.GOOGLE_TRENDS_CACHE_SECONDS,
                    result,
                )
        return result
    except Exception as exc:  # noqa: BLE001 - return explicit status
        status, message = _classify_error(exc)
        logger.warning("Google Trends request failed: %s: %s", type(exc).__name__, str(exc)[:300])
        result = _empty(
            status,
            message,
            keyword=keyword,
            geo=geo,
            geo_label=geo_label,
            timeframe=timeframe,
            cached=False,
        )
        with _CACHE_LOCK:
            _CACHE[cache_key] = (now + 300, result)
        return result


def status() -> dict:
    try:
        _load_pytrends()
        available = True
        detail = "pytrends is installed"
    except TrendsUnavailable as exc:
        available = False
        detail = str(exc)
    return {
        "name": "Google Trends",
        "enabled": bool(settings.GOOGLE_TRENDS_ENABLED),
        "available": available,
        "status": "ready" if settings.GOOGLE_TRENDS_ENABLED and available else "not_configured",
        "detail": detail,
        "source_type": "unofficial/community API",
        "note": "Relative interest only (0-100); never absolute search volume.",
        "cache_seconds": settings.GOOGLE_TRENDS_CACHE_SECONDS,
    }
