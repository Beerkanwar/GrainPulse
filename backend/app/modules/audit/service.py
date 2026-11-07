import json
import logging
from datetime import datetime, timezone
from typing import Optional, Any
from sqlalchemy.orm import Session
from app.db.models.audit import AuditEvent
from app.db.models.user import User

logger = logging.getLogger("grainpulse.audit")

def json_serial(obj):
    """JSON serializer for objects not serializable by default json code"""
    if hasattr(obj, 'isoformat'):
        return obj.isoformat()
    if hasattr(obj, '__str__'):
        return str(obj)
    raise TypeError(f"Type {type(obj)} not serializable")

def log_audit_event(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    actor: Optional[User] = None,
    before_state: Optional[Any] = None,
    after_state: Optional[Any] = None,
    reason: Optional[str] = None,
    ip_address: Optional[str] = None
) -> Optional[AuditEvent]:
    try:
        actor_id = actor.id if actor else None
        actor_username = actor.username if actor else "SYSTEM"
        actor_role = actor.roles[0].name if actor and actor.roles else "SYSTEM"

        before_str = json.dumps(before_state, default=json_serial) if before_state is not None else None
        after_str = json.dumps(after_state, default=json_serial) if after_state is not None else None

        audit_entry = AuditEvent(
            actor_id=actor_id,
            actor_username=actor_username,
            actor_role=actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before_state=before_str,
            after_state=after_str,
            reason=reason,
            ip_address=ip_address,
            timestamp=datetime.now(timezone.utc)
        )
        db.add(audit_entry)
        # Flush so it gets created in the transaction
        db.flush()
        return audit_entry
    except Exception as e:
        logger.critical(
            f"[SECURITY AUDIT FAILURE] Failed to record audit event for action='{action}', "
            f"entity_type='{entity_type}', entity_id='{entity_id}', actor='{actor.username if actor else 'SYSTEM'}': {e}",
            exc_info=True
        )
        raise

