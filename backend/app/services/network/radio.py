"""CNS: how far a tower's signal reaches.

Path loss uses the Okumura-Hata model (valid for 150-1500 MHz). Each technology
is modelled on its low coverage band, because that band decides the range.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Radio:
    label: str
    freq_mhz: float
    eirp_dbm: float  # power leaving the antenna, on the channel phones measure
    min_signal_dbm: float  # below this TRAI counts the signal as poor


# min_signal_dbm: TRAI drive-test limits (-110 for 5G/4G, -90 for 3G, -85 for 2G).
# eirp_dbm: typical macro-tower assumptions.
RADIOS: dict[str, Radio] = {
    "GSM": Radio("2G", 900, 55, -85),
    "UMTS": Radio("3G", 900, 45, -90),
    "LTE": Radio("4G", 850, 30, -110),
    "NR": Radio("5G", 700, 30, -110),
}

TOWER_HEIGHT_M = 40.0
PHONE_HEIGHT_M = 1.5
# Extra loss kept in reserve for walls, trees and hills.
FADE_MARGIN_DB = 20.0
MIN_DISTANCE_KM = 0.05
SUBURBAN_DENSITY = 1000  # people per sq km


def area_type(density_per_sqkm: float) -> str:
    return "suburban" if density_per_sqkm >= SUBURBAN_DENSITY else "rural"


def _hata_terms(freq_mhz: float, area: str) -> tuple[float, float]:
    """Return (loss at 1 km, extra loss per tenfold distance)."""
    lf = math.log10(freq_mhz)
    lh = math.log10(TOWER_HEIGHT_M)
    phone = (1.1 * lf - 0.7) * PHONE_HEIGHT_M - (1.56 * lf - 0.8)
    loss = 69.55 + 26.16 * lf - 13.82 * lh - phone
    if area == "suburban":
        loss -= 2 * math.log10(freq_mhz / 28) ** 2 + 5.4
    else:  # open rural land
        loss -= 4.78 * lf**2 - 18.33 * lf + 40.94
    return loss, 44.9 - 6.55 * lh


def path_loss_db(freq_mhz: float, distance_km: float, area: str) -> float:
    at_1km, slope = _hata_terms(freq_mhz, area)
    return at_1km + slope * math.log10(max(distance_km, MIN_DISTANCE_KM))


def signal_dbm(radio: str, distance_km: float, area: str) -> float:
    r = RADIOS[radio]
    return r.eirp_dbm - path_loss_db(r.freq_mhz, distance_km, area) - FADE_MARGIN_DB


def signal_margin_db(radio: str, distance_km: float, area: str) -> float:
    """dB above (+) or below (-) the minimum usable signal."""
    return signal_dbm(radio, distance_km, area) - RADIOS[radio].min_signal_dbm


def range_km(radio: str, area: str) -> float:
    """Distance at which the signal falls to the minimum usable level."""
    r = RADIOS[radio]
    at_1km, slope = _hata_terms(r.freq_mhz, area)
    allowed = r.eirp_dbm - FADE_MARGIN_DB - r.min_signal_dbm
    return 10 ** ((allowed - at_1km) / slope)
