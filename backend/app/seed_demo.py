"""Create demo accounts and institutions for local evaluation.

Run:  .venv/bin/python -m app.seed_demo
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import Institution, User, UserProfile
from app.services import catalog

DEMO_USERS: list[dict[str, Any]] = [
    {
        "full_name": "Demo Entrepreneur",
        "email": "entrepreneur@gramsetu.in",
        "mobile": "9876543210",
        "password": "Demo@1234",
        "role": "entrepreneur",
        "state": "Karnataka",
        "district": "Mandya",
        "block": "Srirangapatna",
        "gram_panchayat": "Arakere",
        "village": "Arakere",
        "capital": 100000,
        "experience": "beginner",
    },
    {
        "full_name": "Institutional Officer",
        "email": "officer@gramsetu.in",
        "mobile": "9876543211",
        "password": "Demo@1234",
        "role": "institutional_officer",
        "state": "Karnataka",
        "district": "Mandya",
        "block": "Mandya",
        "gram_panchayat": "—",
        "village": "Mandya",
        "capital": 0,
        "experience": "none",
    },
    {
        "full_name": "Platform Administrator",
        "email": "admin@gramsetu.in",
        "mobile": "9876543212",
        "password": "Demo@1234",
        "role": "administrator",
        "state": "Karnataka",
        "district": "Bengaluru Urban",
        "block": "—",
        "gram_panchayat": "—",
        "village": "Bengaluru",
        "capital": 0,
        "experience": "none",
    },
]


def seed_demo_data(db: Session) -> None:
    """Seed demo institutions and users idempotently."""
    catalog.seed(db)
    if not db.query(Institution).first():
        db.add_all(
            [
                Institution(name="Gramin Bank of Karnataka", type="bank",
                            state="Karnataka", district="Mandya",
                            contact_email="mandya@graminbank.example"),
                Institution(name="District Rural Development Agency", type="government",
                            state="Karnataka", district="Mandya",
                            contact_email="drda@example.gov.in"),
            ]
        )
        db.commit()

    inst = db.query(Institution).first()
    for spec in DEMO_USERS:
        if db.query(User).filter(User.email == spec["email"]).first():
            continue
        user = User(
            full_name=spec["full_name"],
            email=spec["email"],
            mobile=spec["mobile"],
            password_hash=hash_password(spec["password"]),
            role=spec["role"],
            language="en",
            is_verified=True,
            consent_data_use=True,
            institution_id=inst.id if (inst and spec["role"] == "institutional_officer") else None,
        )
        user.profile = UserProfile(
            state=spec["state"], district=spec["district"], block=spec["block"],
            gram_panchayat=spec["gram_panchayat"], village=spec["village"],
            available_capital=spec["capital"], business_experience=spec["experience"],
        )
        db.add(user)
    db.commit()


def main() -> None:
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        seed_demo_data(db)
        print("Demo data ready. Accounts (password Demo@1234):")
        for spec in DEMO_USERS:
            print(f"  {spec['role']:24s} {spec['email']}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
