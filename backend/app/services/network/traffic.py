"""CNS: call load, internet load and tamper protection."""

from __future__ import annotations

import hashlib
import hmac

# TRAI national averages, quarter ending Sep 2026. State figures are in trai.py.
CALL_MINUTES_PER_MONTH = 924
DATA_GB_PER_MONTH = 29.38
PHONES_PER_100 = 60.72  # rural wireless tele-density
INTERNET_PER_100 = 49.52  # rural internet subscribers

DAYS_PER_MONTH = 30.4
CALL_LENGTH_MIN = 2.0  # assumption
ACTIVE_USER_MBPS = 1.0  # assumption: average use while someone is online

# Assumed capacity of one cell (one antenna sector on one band).
VOICE_CHANNELS = {"GSM": 22, "UMTS": 60, "LTE": 100, "NR": 100}
CELL_MBPS = {"GSM": 0.2, "UMTS": 5.0, "LTE": 40.0, "NR": 120.0}


def erlang_b(offered_erlangs: float, channels: int) -> float:
    """Probability that a new call is blocked because every channel is busy.

    Uses the recursive form, so there are no huge factorials:
        B(0) = 1,   B(n) = A*B(n-1) / (n + A*B(n-1))
    """
    if offered_erlangs <= 0:
        return 0.0
    if channels <= 0:
        return 1.0
    blocked = 1.0
    for n in range(1, channels + 1):
        blocked = offered_erlangs * blocked / (n + offered_erlangs * blocked)
    return blocked


def call_load(phones: float, hour_share: float,
              minutes_per_month: float = CALL_MINUTES_PER_MONTH) -> tuple[float, float]:
    """Return (calls in the hour, offered load in Erlangs)."""
    minutes = phones * minutes_per_month / DAYS_PER_MONTH * hour_share
    return minutes / CALL_LENGTH_MIN, minutes / 60


def data_load_mbps(internet_users: float, hour_share: float) -> float:
    """Average megabits per second needed during the hour."""
    megabits = internet_users * DATA_GB_PER_MONTH / DAYS_PER_MONTH * hour_share * 8000
    return megabits / 3600


def people_online(demand_mbps: float, internet_users: float) -> float:
    """Average number of people using the internet at the same moment."""
    return min(internet_users, demand_mbps / ACTIVE_USER_MBPS)


def user_speed_mbps(cell_mbps: float, load: float) -> float:
    """Speed one user sees when active users share a cell equally.

    Processor-sharing queue: speed = capacity * (1 - load). Near or past full
    load the formula reaches zero, so the last 5% is shared by the excess demand.
    """
    if load < 0.95:
        return cell_mbps * (1 - load)
    return cell_mbps * 0.05 * (0.95 / load)


def status_for(load: float, blocking: float) -> str:
    if load >= 0.95 or blocking > 0.02:
        return "overloaded"
    if load >= 0.7 or blocking >= 0.01:
        return "busy"
    return "normal"


SIGNED_FIELDS = ("people", "calls_per_hour", "data_mbps", "load_pct", "blocking_pct")


def _message(towers: list[dict]) -> bytes:
    # Fixed decimals: JavaScript turns 5.0 into 5, which would break the signature.
    lines = [
        "|".join([str(t["id"]), str(t["status"])] + [f"{float(t[f]):.2f}" for f in SIGNED_FIELDS])
        for t in sorted(towers, key=lambda t: str(t["id"]))
    ]
    return "\n".join(lines).encode()


def sign(towers: list[dict], secret: str) -> str:
    key = hmac.new(secret.encode(), b"network-coverage-v1", hashlib.sha256).digest()
    return hmac.new(key, _message(towers), hashlib.sha256).hexdigest()


def verify(towers: list[dict], signature: str, secret: str) -> bool:
    # compare_digest takes the same time for every input, so timing leaks nothing.
    return hmac.compare_digest(sign(towers, secret).encode(), signature.encode())
