from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import Application, Institution, User
from app.schemas import ApplicationCreate, ApplicationOut, ApplicationReview
from app.services.audit import log_action

router = APIRouter(prefix="/applications", tags=["applications"])


@router.post("/", response_model=ApplicationOut, status_code=201)
def create_application(
    payload: ApplicationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    institution = None
    if payload.institution_id:
        institution = db.get(Institution, payload.institution_id)
        if not institution:
            raise HTTPException(status_code=404, detail="Institution not found")
    elif user.institution_id:
        institution = db.get(Institution, user.institution_id)
    app_row = Application(
        user_id=user.id,
        institution_id=institution.id if institution else None,
        report_id=payload.report_id,
        scheme_code=payload.scheme_code,
        requested_amount=payload.requested_amount,
        status="submitted",
    )
    db.add(app_row)
    log_action(
        db, user, "application_submitted", "application", app_row.id,
        {"amount": payload.requested_amount, "scheme": payload.scheme_code},
    )
    db.commit()
    db.refresh(app_row)
    return app_row


@router.get("/", response_model=list[ApplicationOut])
def list_my_applications(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    q = db.query(Application)
    if user.role == "entrepreneur":
        q = q.filter(Application.user_id == user.id)
    elif user.role == "institutional_officer" and user.institution_id:
        q = q.filter(Application.institution_id == user.institution_id)
    return q.order_by(Application.created_at.desc()).all()


@router.patch("/{application_id}/review", response_model=ApplicationOut)
def review_application(
    application_id: str,
    payload: ApplicationReview,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role not in ("institutional_officer", "administrator"):
        raise HTTPException(status_code=403, detail="Officer access required")
    app_row = db.get(Application, application_id)
    if not app_row:
        raise HTTPException(status_code=404, detail="Application not found")
    if (
        user.role == "institutional_officer"
        and user.institution_id
        and app_row.institution_id
        and app_row.institution_id != user.institution_id
    ):
        raise HTTPException(status_code=403, detail="Not authorised for this institution")
    allowed = {"under_review", "approved", "rejected", "need_more_info", "submitted"}
    if payload.status not in allowed:
        raise HTTPException(status_code=400, detail="Invalid status")
    app_row.status = payload.status
    app_row.officer_comments = payload.officer_comments
    app_row.reviewed_by = user.id
    log_action(
        db, user, "application_reviewed", "application", app_row.id,
        {"status": payload.status},
    )
    db.commit()
    db.refresh(app_row)
    return app_row
