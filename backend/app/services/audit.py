from datetime import UTC
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.hashing import content_hash
from app.core.timeutil import utc_now
from app.models import AuditLog

GENESIS = "0" * 64
_CHAIN_LOCK = 742_001


def _row_hash(row: AuditLog) -> str:
    return content_hash(
        {
            "prev": row.prev_hash,
            "at": row.occurred_at.astimezone(UTC).isoformat(),
            "actor": [row.actor_type, row.actor_id],
            "action": row.action,
            "entity": [row.entity_type, row.entity_id],
            "details": row.details,
        }
    )


def record(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: UUID | None = None,
    actor_type: str = "SYSTEM",
    actor_id: UUID | None = None,
    details: dict[str, Any] | None = None,
    ip_hash: str | None = None,
) -> AuditLog:
    """Append one entry. The advisory lock keeps the hash chain linear under concurrency."""
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _CHAIN_LOCK})
    previous = db.scalar(select(AuditLog.row_hash).order_by(AuditLog.id.desc()).limit(1))
    row = AuditLog(
        occurred_at=utc_now(),
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
        ip_hash=ip_hash,
        prev_hash=previous or GENESIS,
    )
    row.row_hash = _row_hash(row)
    db.add(row)
    db.flush()
    return row


def verify_chain(db: Session) -> tuple[int, int | None]:
    """Returns (entries checked, id of the first broken entry or None)."""
    expected, count = GENESIS, 0
    for row in db.scalars(select(AuditLog).order_by(AuditLog.id)):
        if row.prev_hash != expected or _row_hash(row) != row.row_hash:
            return count, row.id
        expected, count = row.row_hash, count + 1
    return count, None


def count_entries(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(AuditLog)) or 0
