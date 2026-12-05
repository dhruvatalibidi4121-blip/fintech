from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import (
    BusinessRecommendation,
    CompetitorLocation,
    MarketAnalysis,
    User,
)
from app.schemas import (
    CompetitorOut,
    MarketRequest,
    MarketResponse,
    RecommendationOut,
    RecommendationRequest,
)
from app.services import market as market_service
from app.services import subscriptions as subscription_service

router = APIRouter(prefix="/market", tags=["market"])


@router.post("/analyse", response_model=MarketResponse)
def analyse(
    payload: MarketRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = market_service.run_analysis(db, user, payload.model_dump())
    competitors = (
        db.query(CompetitorLocation)
        .filter(CompetitorLocation.analysis_id == analysis.id)
        .order_by(CompetitorLocation.distance_km)
        .all()
    )
    return MarketResponse(
        analysis={
            "id": analysis.id,
            "radius_km": analysis.radius_km,
            "population": analysis.population,
            "households": analysis.households,
            "potential_customers": analysis.potential_customers,
            "purchasing_power_index": analysis.purchasing_power_index,
            "demand_index": analysis.demand_index,
            "accessibility_score": analysis.accessibility_score,
            "competitor_count": analysis.competitor_count,
            "data_source": analysis.data_source,
            "confidence": analysis.confidence,
            "is_demo": analysis.is_demo,
            "payload": analysis.payload,
            "created_at": analysis.created_at.isoformat(),
        },
        competitors=[CompetitorOut.model_validate(c) for c in competitors],
        gaps=(analysis.payload or {}).get("gaps", []),
    )


@router.get("/analyses")
def list_analyses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(MarketAnalysis)
        .filter(MarketAnalysis.user_id == user.id)
        .order_by(MarketAnalysis.created_at.desc())
        .limit(25)
        .all()
    )
    return [
        {
            "id": a.id,
            "village": (a.payload or {}).get("village", ""),
            "district": (a.payload or {}).get("district", ""),
            "demand_index": a.demand_index,
            "competitor_count": a.competitor_count,
            "population": a.population,
            "is_demo": a.is_demo,
            "confidence": a.confidence,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.get("/analyses/{analysis_id}")
def get_analysis(
    analysis_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = db.get(MarketAnalysis, analysis_id)
    if not analysis or analysis.user_id != user.id:
        raise HTTPException(status_code=404, detail="Analysis not found")
    competitors = (
        db.query(CompetitorLocation)
        .filter(CompetitorLocation.analysis_id == analysis.id)
        .all()
    )
    return {
        "analysis": {
            "id": analysis.id,
            "radius_km": analysis.radius_km,
            "population": analysis.population,
            "households": analysis.households,
            "potential_customers": analysis.potential_customers,
            "purchasing_power_index": analysis.purchasing_power_index,
            "demand_index": analysis.demand_index,
            "accessibility_score": analysis.accessibility_score,
            "competitor_count": analysis.competitor_count,
            "data_source": analysis.data_source,
            "confidence": analysis.confidence,
            "is_demo": analysis.is_demo,
            "payload": analysis.payload,
        },
        "competitors": [
            {
                "id": c.id,
                "name": c.name,
                "category": c.category,
                "latitude": c.latitude,
                "longitude": c.longitude,
                "distance_km": c.distance_km,
                "source": c.source,
                "is_demo": c.is_demo,
            }
            for c in competitors
        ],
        "gaps": (analysis.payload or {}).get("gaps", []),
    }


@router.post("/recommendations", response_model=list[RecommendationOut])
def recommend(
    payload: RecommendationRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = None
    if payload.analysis_id:
        analysis = db.get(MarketAnalysis, payload.analysis_id)
        if not analysis or analysis.user_id != user.id:
            raise HTTPException(status_code=404, detail="Analysis not found")
    else:
        analysis = (
            db.query(MarketAnalysis)
            .filter(MarketAnalysis.user_id == user.id)
            .order_by(MarketAnalysis.created_at.desc())
            .first()
        )
    if not analysis:
        raise HTTPException(
            status_code=400,
            detail="Run a village market analysis first to generate recommendations.",
        )

    _, allowed_count = subscription_service.enforce_quota(
        db, user, "recommendations", payload.limit
    )
    rows = market_service.generate_recommendations(
        db, analysis, payload.available_capital, payload.category, allowed_count
    )
    # Replace any prior recommendations for this analysis to avoid duplicates.
    db.query(BusinessRecommendation).filter(
        BusinessRecommendation.analysis_id == analysis.id
    ).delete()
    created = []
    for r in rows:
        rec = BusinessRecommendation(
            user_id=user.id,
            analysis_id=analysis.id,
            category_slug=r["category_slug"],
            business_name=r["business_name"],
            opportunity_score=r["opportunity_score"],
            estimated_investment=r["estimated_investment"],
            demand_level=r["demand_level"],
            competition_level=r["competition_level"],
            potential_customers=r["potential_customers"],
            monthly_expenses=r["monthly_expenses"],
            monthly_revenue=r["monthly_revenue"],
            monthly_profit=r["monthly_profit"],
            break_even_months=r["break_even_months"],
            risks=r["risks"],
            resources=r["resources"],
            reasoning=r["reasoning"],
            payload=r["payload"],
            is_demo=r["is_demo"],
        )
        db.add(rec)
        created.append(rec)
    if created:
        subscription_service.consume_quota(
            db, user, "recommendations", len(created)
        )
    db.commit()
    for rec in created:
        db.refresh(rec)
    return created


@router.get("/recommendations", response_model=list[RecommendationOut])
def list_recommendations(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return (
        db.query(BusinessRecommendation)
        .filter(BusinessRecommendation.user_id == user.id)
        .order_by(BusinessRecommendation.created_at.desc())
        .all()
    )


@router.get("/recommendations/{rec_id}", response_model=RecommendationOut)
def get_recommendation(
    rec_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.get(BusinessRecommendation, rec_id)
    if not rec or rec.user_id != user.id:
        raise HTTPException(status_code=404, detail="Recommendation not found")
    return rec
