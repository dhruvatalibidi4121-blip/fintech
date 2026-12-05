"""Lightweight startup migrations for local SQLite databases.

The project has no Alembic revision history, and ``create_all`` never alters
existing tables. Legacy installations can therefore drift from the ORM. This
module repairs known drift in place while preserving rows.
"""

from __future__ import annotations

import logging

from sqlalchemy import inspect

from app.core.database import engine
from app.models import RevenueEvent

logger = logging.getLogger("gram-setu.migrations")

_LEGACY_REVENUE_COLUMNS = {"entity", "entity_id", "detail", "ip_address"}
_REVENUE_INDEXES = (
    "ix_revenue_events_user_id",
    "ix_revenue_events_event_type",
)


def run_startup_migrations() -> None:
    if engine.dialect.name != "sqlite":
        return
    _repair_revenue_events()


def _column_names(conn, table: str) -> set[str]:
    return {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info('{table}')")}


def _repair_revenue_events() -> None:
    inspector = inspect(engine)
    if not inspector.has_table("revenue_events"):
        return

    with engine.connect() as conn:
        columns = _column_names(conn, "revenue_events")
    if not (_LEGACY_REVENUE_COLUMNS & columns):
        return

    model_columns = [c.name for c in RevenueEvent.__table__.columns]
    shared = [c for c in model_columns if c in columns]
    if not shared:
        logger.error("Cannot repair revenue_events: no shared columns found")
        return

    logger.warning(
        "Repairing legacy revenue_events schema (extra columns: %s)",
        ", ".join(sorted(_LEGACY_REVENUE_COLUMNS & columns)),
    )
    column_list = ", ".join(shared)
    with engine.begin() as conn:
        for index in _REVENUE_INDEXES:
            conn.exec_driver_sql(f"DROP INDEX IF EXISTS {index}")
        conn.exec_driver_sql("ALTER TABLE revenue_events RENAME TO revenue_events_legacy")
        RevenueEvent.__table__.create(bind=conn)  # type: ignore[attr-defined]
        conn.exec_driver_sql(
            f"INSERT INTO revenue_events ({column_list}) "
            f"SELECT {column_list} FROM revenue_events_legacy"
        )
        conn.exec_driver_sql("DROP TABLE revenue_events_legacy")
    logger.info("revenue_events schema repaired successfully")
