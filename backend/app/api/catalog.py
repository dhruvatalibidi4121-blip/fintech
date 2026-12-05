from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import BusinessCategory, BusinessOpportunity, GovernmentScheme, Institution
from app.schemas import CategoryOut, SchemeOut

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/categories", response_model=list[CategoryOut])
def categories(db: Session = Depends(get_db)):
    return (
        db.query(BusinessCategory)
        .filter(BusinessCategory.is_active.is_(True))
        .order_by(BusinessCategory.name)
        .all()
    )


@router.get("/schemes", response_model=list[SchemeOut])
def schemes(db: Session = Depends(get_db)):
    return (
        db.query(GovernmentScheme)
        .filter(GovernmentScheme.is_active.is_(True))
        .order_by(GovernmentScheme.max_project_cost)
        .all()
    )


@router.get("/institutions")
def public_institutions(db: Session = Depends(get_db)):
    return [
        {
            "id": i.id,
            "name": i.name,
            "type": i.type,
            "state": i.state,
            "district": i.district,
        }
        for i in db.query(Institution).filter(Institution.is_active.is_(True)).all()
    ]


@router.get("/opportunities")
def opportunities(db: Session = Depends(get_db)):
    rows = db.query(BusinessOpportunity).all()
    return [
        {
            "id": o.id,
            "category_slug": o.category_slug,
            "name": o.name,
            "min_investment": o.min_investment,
            "max_investment": o.max_investment,
            "risk_level": o.risk_level,
            "required_resources": o.required_resources,
            "is_demo": o.is_demo,
        }
        for o in rows
    ]
