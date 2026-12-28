from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.security import get_current_user
from app.models import User
from app.services.network import service, village_cells

router = APIRouter(prefix="/network", tags=["network"])


class CoverageRequest(BaseModel):
    state: str = Field(min_length=1, max_length=80)
    district: str = Field(min_length=1, max_length=80)
    block: str = Field(default="", max_length=80)
    village: str = Field(min_length=1, max_length=80)
    latitude: float | None = Field(default=None, ge=6, le=38)
    longitude: float | None = Field(default=None, ge=67, le=98)
    radius_km: float = Field(default=4, ge=2, le=5)


class SignedTower(BaseModel):
    id: str = Field(max_length=20)
    status: Literal["normal", "busy", "overloaded"]
    people: float
    calls_per_hour: float
    data_mbps: float
    load_pct: float
    blocking_pct: float


class VerifyRequest(BaseModel):
    towers: list[SignedTower] = Field(max_length=2000)
    signature: str = Field(min_length=64, max_length=64)


@router.post("/coverage")
def coverage(payload: CoverageRequest, _user: User = Depends(get_current_user)) -> dict:
    return service.analyse(**payload.model_dump())


@router.get("/villages")
def villages(_user: User = Depends(get_current_user)) -> dict:
    return village_cells.load()


@router.post("/verify")
def verify(payload: VerifyRequest, _user: User = Depends(get_current_user)) -> dict:
    return {"valid": service.verify([t.model_dump() for t in payload.towers], payload.signature)}
