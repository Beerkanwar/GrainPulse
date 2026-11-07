import io
import csv
from fastapi import APIRouter, Depends, HTTPException, status, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from app.db.session import get_db
from app.db.models.audit import AuditEvent
from app.db.models.user import User
from app.core.auth import get_current_user, require_permission
from app.core.rbac import PermissionEnum

router = APIRouter(prefix="/audit-events", tags=["Audit Log & Governance"])

class AuditEventResponse(BaseModel):
    id: str
    actor_id: Optional[str] = None
    actor_username: str
    actor_role: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    before_state: Optional[str] = None
    after_state: Optional[str] = None
    reason: Optional[str] = None
    ip_address: Optional[str] = None
    timestamp: datetime

    class Config:
        from_attributes = True

@router.get("", response_model=List[AuditEventResponse])
def get_audit_events(
    response: Response,
    entity_type: Optional[str] = None,
    action: Optional[str] = None,
    actor_username: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.AUDIT_VIEW))
):
    query = db.query(AuditEvent)
    if entity_type:
        query = query.filter(AuditEvent.entity_type == entity_type)
    if action:
        query = query.filter(AuditEvent.action == action)
    if actor_username:
        query = query.filter(AuditEvent.actor_username == actor_username)
    if start_date:
        query = query.filter(AuditEvent.timestamp >= start_date)
    if end_date:
        query = query.filter(AuditEvent.timestamp <= end_date)

    total_count = query.count()
    response.headers["X-Total-Count"] = str(total_count)

    return query.order_by(AuditEvent.timestamp.desc()).offset(offset).limit(limit).all()

@router.get("/export")
def export_audit_events(
    entity_type: Optional[str] = None,
    action: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.AUDIT_VIEW))
):
    query = db.query(AuditEvent)
    if entity_type:
        query = query.filter(AuditEvent.entity_type == entity_type)
    if action:
        query = query.filter(AuditEvent.action == action)
    if start_date:
        query = query.filter(AuditEvent.timestamp >= start_date)
    if end_date:
        query = query.filter(AuditEvent.timestamp <= end_date)

    events = query.order_by(AuditEvent.timestamp.desc()).limit(5000).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Timestamp_UTC", "Actor_Username", "Actor_Role", "Action", "Entity_Type", "Entity_ID", "Reason", "IP_Address"])
    for e in events:
        writer.writerow([
            e.timestamp.isoformat() if e.timestamp else "",
            e.actor_username,
            e.actor_role or "",
            e.action,
            e.entity_type,
            e.entity_id or "",
            e.reason or "",
            e.ip_address or ""
        ])

    output.seek(0)
    filename = f"grainpulse_audit_trail_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/{event_id}", response_model=AuditEventResponse)
def get_audit_event_by_id(
    event_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.AUDIT_VIEW))
):
    event = db.query(AuditEvent).filter(AuditEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Audit event not found")
    return event

