from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import (
    AIConversation,
    BusinessRecommendation,
    LoanCalculation,
    MarketAnalysis,
    SubscriptionPlan,
    User,
)
from app.schemas import ChatRequest, ChatResponse
from app.services import advisor
from app.services import subscriptions as subscription_service

router = APIRouter(prefix="/ai", tags=["ai"])


def _build_context(db: Session, user: User) -> dict:
    profile = user.profile
    analysis = (
        db.query(MarketAnalysis)
        .filter(MarketAnalysis.user_id == user.id)
        .order_by(MarketAnalysis.created_at.desc())
        .first()
    )
    recs = (
        db.query(BusinessRecommendation)
        .filter(BusinessRecommendation.user_id == user.id)
        .order_by(BusinessRecommendation.opportunity_score.desc())
        .limit(5)
        .all()
    )
    loan = (
        db.query(LoanCalculation)
        .filter(LoanCalculation.user_id == user.id)
        .order_by(LoanCalculation.created_at.desc())
        .first()
    )
    subscription, plan, usage = subscription_service.plan_for_user(db, user)
    plans = (
        db.query(SubscriptionPlan)
        .filter(SubscriptionPlan.is_active.is_(True))
        .order_by(SubscriptionPlan.sort_order)
        .all()
    )
    return {
        "language": user.language,
        "village": profile.village if profile else None,
        "gram_panchayat": profile.gram_panchayat if profile else None,
        "block": profile.block if profile else None,
        "district": profile.district if profile else None,
        "state": profile.state if profile else None,
        "location": ", ".join(
            filter(None, [profile.village, profile.block, profile.district, profile.state])
        ) if profile else None,
        "available_capital": profile.available_capital if profile else None,
        "preferred_category": profile.preferred_category if profile else None,
        "business_experience": profile.business_experience if profile else None,
        "available_resources": profile.available_resources if profile else None,
        "market": {
            "village": (analysis.payload or {}).get("village") if analysis else None,
            "demand_index": analysis.demand_index if analysis else None,
            "competitor_count": analysis.competitor_count if analysis else None,
            "population": analysis.population if analysis else None,
            "data_source": analysis.data_source if analysis else None,
            "confidence": analysis.confidence if analysis else None,
            "is_demo": analysis.is_demo if analysis else None,
        } if analysis else None,
        "top_recommendations": [
            {
                "business": r.business_name,
                "score": r.opportunity_score,
                "estimated_investment": r.estimated_investment,
                "monthly_profit": r.monthly_profit,
                "demand_level": r.demand_level,
                "competition_level": r.competition_level,
            }
            for r in recs
        ],
        "latest_loan": {
            "project_cost": loan.project_cost if loan else None,
            "scheme": loan.scheme_code if loan else None,
            "eligible_loan": loan.eligible_loan if loan else None,
            "quarterly_instalment": loan.quarterly_instalment if loan else None,
        } if loan else None,
        "subscription": {
            "plan_code": plan.code,
            "plan_name": plan.name,
            "status": subscription.status,
            "billing_cycle": subscription.billing_cycle,
            "current_period_end": subscription.current_period_end.isoformat(),
            "cancel_at_period_end": subscription.cancel_at_period_end,
            "limits": plan.limits,
            "features": plan.features,
            "usage": {
                "recommendations_used": usage.recommendations_used,
                "ai_queries_used": usage.ai_queries_used,
                "feasibility_reports_used": usage.feasibility_reports_used,
            },
        },
        "available_plans": [
            {
                "code": item.code,
                "name": item.name,
                "price_monthly": item.price_monthly,
                "price_yearly": item.price_yearly,
                "audience": item.audience,
                "limits": item.limits,
                "features": item.features,
            }
            for item in plans
        ],
        "pay_per_use_reports": subscription_service.report_catalog(),
    }


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subscription_service.enforce_quota(db, user, "ai_queries", 1)
    language = payload.language or user.language or "en"
    session_key = payload.session_key or uuid.uuid4().hex
    context = _build_context(db, user)
    if payload.context:
        context.update({k: v for k, v in payload.context.items() if v is not None})

    convo = (
        db.query(AIConversation)
        .filter(AIConversation.user_id == user.id, AIConversation.session_key == session_key)
        .first()
    )
    history = list(convo.messages or []) if convo else []
    reply, engine = advisor.respond(payload.message, language, context, history=history)

    if not convo:
        convo = AIConversation(
            user_id=user.id,
            session_key=session_key,
            title=payload.message[:80],
            language=language,
            messages=[],
            engine=engine,
        )
        db.add(convo)
    messages = list(convo.messages or [])
    messages.append({"role": "user", "content": payload.message})
    messages.append({"role": "assistant", "content": reply, "engine": engine})
    convo.messages = messages
    convo.engine = engine
    convo.language = language
    subscription_service.consume_quota(db, user, "ai_queries", 1)
    db.commit()
    db.refresh(convo)

    return ChatResponse(
        session_key=session_key,
        reply=reply,
        language=language,
        engine=engine,
        suggestions=advisor.suggestions_for(language),
        conversation_id=convo.id,
    )


@router.get("/conversations")
def list_conversations(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    rows = (
        db.query(AIConversation)
        .filter(AIConversation.user_id == user.id)
        .order_by(AIConversation.updated_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": c.id,
            "session_key": c.session_key,
            "title": c.title,
            "language": c.language,
            "engine": c.engine,
            "message_count": len(c.messages or []),
            "updated_at": c.updated_at.isoformat(),
        }
        for c in rows
    ]


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    convo = db.get(AIConversation, conversation_id)
    if not convo or convo.user_id != user.id:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Conversation not found")
    return {
        "id": convo.id,
        "session_key": convo.session_key,
        "title": convo.title,
        "language": convo.language,
        "engine": convo.engine,
        "messages": convo.messages,
    }
