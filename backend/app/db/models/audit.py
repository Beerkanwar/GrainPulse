from sqlalchemy import Column, String, Integer, DateTime, Text, event
from datetime import datetime, timezone
from app.db.base import Base, TimestampMixin

class AuditEvent(Base, TimestampMixin):
    __tablename__ = "audit_events"

    actor_id = Column(String(36), nullable=True, index=True)
    actor_username = Column(String(100), nullable=False, index=True)
    actor_role = Column(String(50), nullable=True)
    action = Column(String(50), nullable=False, index=True)
    # CREATE, UPDATE, SUBMIT, APPROVE, REJECT, POST, REVERSE, LOCK, REOPEN, IMPORT, LOGIN

    entity_type = Column(String(50), nullable=False, index=True)
    # GOODS_RECEIPT, QUALITY_SAMPLE, STOCK_MOVEMENT, PRODUCTION_RUN, UTILITY_READING, COST_POLICY, PERIOD_LOCK, SUPPLIER, USER
    entity_id = Column(String(50), nullable=True, index=True)

    before_state = Column(Text, nullable=True) # JSON snapshot
    after_state = Column(Text, nullable=True)  # JSON snapshot
    reason = Column(Text, nullable=True)
    ip_address = Column(String(50), nullable=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

@event.listens_for(AuditEvent, 'before_update')
def audit_event_prevent_update(mapper, connection, target):
    raise ValueError("AuditEvent records are append-only and strictly immutable.")

@event.listens_for(AuditEvent, 'before_delete')
def audit_event_prevent_delete(mapper, connection, target):
    raise ValueError("AuditEvent records are append-only and cannot be deleted.")

class Attachment(Base, TimestampMixin):
    __tablename__ = "attachments"

    entity_type = Column(String(50), nullable=False, index=True)
    entity_id = Column(String(50), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    mime_type = Column(String(100), nullable=False)
    file_checksum = Column(String(64), nullable=False)
    uploaded_by = Column(String(100), nullable=False)

