"""Audit trail helper.

`log_action` only *adds* the row to the session; the caller's `db.commit()` saves it
together with the change itself, so a change and its audit entry succeed or fail together.
"""
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from .models import AuditLog, User


def log_action(
    db: Session,
    actor: User,
    action: str,
    entity_type: str,
    summary: str,
    entity_id: Optional[int] = None,
    details: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id,
        actor_name=actor.name,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary[:500],
        details=details,
    )
    db.add(entry)
    return entry
