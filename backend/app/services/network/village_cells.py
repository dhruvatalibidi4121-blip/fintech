"""People and recorded mobile cells around every village in Mandya district.

The counts were made in Google Earth Engine and saved as a CSV, so the website
needs no Earth Engine sign-in. To update them, run the Colab notebook again,
replace the CSV and change the dates below.
"""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data" / "mandya_villages_people_cells.csv"
DISTRICT, STATE = "Mandya", "Karnataka"
SOURCES = [
    {"name": "People within 1 km", "source": "WorldPop R2025A, year 2025 (CC BY 4.0)",
     "note": "An estimate made from census totals and satellite images, not a count."},
    {"name": "Recorded cells", "source": "OpenCelliD, 2023 copy (CC BY-SA 4.0)",
     "note": "Sent in by phone users, mostly along main roads. One tower usually has many cells."},
    {"name": "Village locations", "source": "DataMeet village boundaries (ODbL)",
     "note": "One point per village, which may not be its busiest part."},
]


@lru_cache(maxsize=1)
def load() -> dict:
    with DATA.open(encoding="utf-8", newline="") as file:
        villages = [{
            "id": number,
            "village": row["village"],
            "taluk": row["taluk"],
            "latitude": float(row["latitude"]),
            "longitude": float(row["longitude"]),
            **{key: int(row[key]) for key in ("people_1km", "cells_1km", "cells_3km", "cells_5km", "networks_5km")},
        } for number, row in enumerate(csv.DictReader(file))]
    return {"district": DISTRICT, "state": STATE, "villages": villages, "sources": SOURCES}
