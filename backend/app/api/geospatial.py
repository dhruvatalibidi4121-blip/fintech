from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import GeospatialAnalysis, User
from app.schemas import GeospatialRequest
from app.services import gee_service, geo
from app.services import geospatial as geospatial_service

router = APIRouter(prefix="/geospatial", tags=["geospatial"])


@router.get("/population")
def gee_population(
    latitude: float = Query(..., ge=-90, le=90, description="Catchment centre latitude"),
    longitude: float = Query(..., ge=-180, le=180, description="Catchment centre longitude"),
    radius: float = Query(..., description="Analysis radius in km: 2, 5 or 10"),
    refresh: bool = Query(False, description="Bypass the cached population result"),
    user: User = Depends(get_current_user),
):
    """Estimate population inside a buffer using Google Earth Engine GHSL data.

    The response always includes an explicit ``status`` and dataset metadata.
    When Earth Engine is not configured/authenticated, ``population`` is null
    rather than a fabricated value.
    """
    try:
        return gee_service.population_status_response(
            latitude, longitude, radius, refresh=refresh
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/search")
def search_locations(
    q: str = Query(min_length=2, max_length=120),
    limit: int = Query(default=6, ge=1, le=10),
    user: User = Depends(get_current_user),
):
    results = geo.search_places(q, limit)
    return {
        "query": q,
        "source": "OpenStreetMap Nominatim (live)" if results else "No live matches",
        "results": results,
    }


@router.post("/analyse")
def analyse(
    payload: GeospatialRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = geospatial_service.run_analysis(db, user, payload.model_dump())
    return geospatial_service.public_payload(analysis)


@router.get("/analyses")
def list_analyses(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(GeospatialAnalysis)
        .filter(GeospatialAnalysis.user_id == user.id)
        .order_by(GeospatialAnalysis.created_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": a.id,
            "title": a.title,
            "latitude": a.latitude,
            "longitude": a.longitude,
            "radius_km": a.radius_km,
            "category": a.category,
            "population": a.population,
            "competitor_count": a.competitor_count,
            "opportunity_score": a.opportunity_score,
            "accessibility_score": a.accessibility_score,
            "confidence": a.confidence,
            "is_demo": a.is_demo,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


def _get_owned(db: Session, user: User, analysis_id: str) -> GeospatialAnalysis:
    analysis = db.get(GeospatialAnalysis, analysis_id)
    if not analysis or analysis.user_id != user.id:
        raise HTTPException(status_code=404, detail="Geospatial analysis not found")
    return analysis


@router.get("/analyses/{analysis_id}")
def get_analysis(
    analysis_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return geospatial_service.public_payload(_get_owned(db, user, analysis_id))


@router.delete("/analyses/{analysis_id}")
def delete_analysis(
    analysis_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = _get_owned(db, user, analysis_id)
    db.delete(analysis)
    db.commit()
    return {"status": "deleted", "id": analysis_id}


@router.get("/analyses/{analysis_id}/report")
def report_pdf(
    analysis_id: str,
    language: str = Query(default="en", pattern="^(en|kn|hi)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = _get_owned(db, user, analysis_id)
    payload = geospatial_service.public_payload(analysis)
    try:
        pdf_bytes = geospatial_service.build_report(payload, language)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail="Could not build report") from exc
    safe_title = "geospatial-report.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_title}"'},
    )
