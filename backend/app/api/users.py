from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import User, UserProfile
from app.schemas import ProfileUpdate, UserOut, UserProfileOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)


@router.patch("/me", response_model=UserOut)
def update_me(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = payload.model_dump(exclude_unset=True)
    profile_fields = {
        "state", "district", "block", "gram_panchayat", "village", "latitude",
        "longitude", "available_capital", "business_experience", "preferred_category",
        "available_resources",
    }
    for field, value in data.items():
        if field in profile_fields:
            if user.profile is None:
                user.profile = UserProfile(user_id=user.id)
            setattr(user.profile, field, value)
        elif field == "full_name" and value:
            user.full_name = value
        elif field == "mobile" and value:
            user.mobile = value
        elif field == "language" and value:
            user.language = value
        elif field == "consent_data_use" and value is not None:
            user.consent_data_use = value
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/me/profile", response_model=UserProfileOut)
def my_profile(user: User = Depends(get_current_user)):
    if user.profile is None:
        return UserProfileOut()
    return UserProfileOut.model_validate(user.profile)
