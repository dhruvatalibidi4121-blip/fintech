from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models import User
from app.schemas import (
    DemandAnalyseRequest,
    DemandSearchEventRequest,
    DemandSurveyRequest,
)
from app.services import demand as demand_service
from app.services import gee_service, google_trends, places_service
from app.services.demand_taxonomy import public_categories

router = APIRouter(prefix="/demand", tags=["local-demand"])


@router.get("/status")
def status(user: User = Depends(get_current_user)):
    return {
        "module": "Mobile Search & Local Demand Intelligence",
        "integrations": [
            google_trends.status(),
            places_service.status(),
            gee_service.status(),
            {
                "name": "OpenStreetMap",
                "enabled": True,
                "configured": True,
                "status": "ready",
                "detail": "Used live for geocoding and competitor locations.",
            },
        ],
        "privacy": {
            "min_group_size": max(2, int(settings.DEMAND_MIN_GROUP_SIZE)),
            "de_identified_search_events": True,
            "no_user_id_ip_or_free_text": True,
            "survey_consent_required": True,
            "location_counts_suppressed_below_min_group": True,
        },
        "notes": [
            "Google Trends values are relative interest (0-100), never search volumes.",
            "No demo search volumes, population or competitor data are generated.",
            "Opportunity scores are modelled decision support, not guarantees.",
        ],
    }


@router.get("/categories")
def categories(user: User = Depends(get_current_user)):
    return {"categories": public_categories()}


@router.post("/search-events")
def create_search_event(
    payload: DemandSearchEventRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return demand_service.create_search_event(db, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/surveys")
def create_survey(
    payload: DemandSurveyRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return demand_service.create_survey(db, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/analyse")
def analyse(
    payload: DemandAnalyseRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return demand_service.analyse(db, user, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/overview")
def overview(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return demand_service.overview(db, user)


@router.get("/analyses")
def list_analyses(
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"analyses": demand_service.list_analyses(db, user, limit=limit)}


@router.get("/analyses/{analysis_id}")
def get_analysis(
    analysis_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = demand_service.get_analysis(db, user, analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Demand analysis not found")
    return demand_service.public_payload(analysis)
