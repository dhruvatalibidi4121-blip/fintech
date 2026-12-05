from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AuditLog, User


def log_action(
    db: Session,
    actor: User | None,
    action: str,
    entity: str = "",
    entity_id: str | None = None,
    detail: dict | None = None,
    ip: str | None = None,
    commit: bool = False,
) -> None:
    db.add(
        AuditLog(
            actor_id=actor.id if actor else None,
            actor_role=actor.role if actor else "anonymous",
            action=action,
            entity=entity,
            entity_id=entity_id,
            detail=detail or {},
            ip_address=ip,
        )
    )
    if commit:
        db.commit()
