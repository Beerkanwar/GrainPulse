from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import List, Optional
from decimal import Decimal
from datetime import datetime, date, timezone

from app.db.session import get_db
from app.db.models.utilities import UtilityMeter, UtilityReading, UtilityTariff
from app.db.models.user import User
from app.core.auth import get_current_user, require_permission
from app.core.rbac import PermissionEnum
from app.modules.utilities.service import calculate_utility_quantity, calculate_utility_cost
from app.modules.audit.service import log_audit_event
from app.core.governance import check_period_not_locked

router = APIRouter(prefix="/utilities", tags=["Utilities Management"])

class UtilityMeterResponse(BaseModel):
    id: str
    meter_code: str
    meter_name: str
    utility_type: str
    uom: str
    location: Optional[str] = None
    is_active: bool

    class Config:
        from_attributes = True

class UtilityReadingCreate(BaseModel):
    meter_id: str
    production_run_id: Optional[str] = None
    reading_date: date
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    start_reading: Optional[Decimal] = None
    end_reading: Optional[Decimal] = None
    direct_quantity: Optional[Decimal] = None
    allocation_method: str = "DIRECT_METER"
    source_type: str = "MANUAL"
    remarks: Optional[str] = None

class UtilityReadingResponse(BaseModel):
    id: str
    plant_code: str
    meter_id: str
    meter_code: Optional[str] = None
    meter_name: Optional[str] = None
    utility_type: Optional[str] = None
    production_run_id: Optional[str] = None
    reading_date: date
    start_reading: Optional[Decimal] = None
    end_reading: Optional[Decimal] = None
    quantity: Decimal
    uom: str
    tariff_rate: Decimal
    total_cost: Decimal
    allocation_method: str
    source_type: str
    status: str

    class Config:
        from_attributes = True

class UtilityTariffResponse(BaseModel):
    id: str
    utility_type: str
    rate: Decimal
    currency: str
    uom: str
    effective_from: datetime
    effective_to: Optional[datetime] = None
    is_active: bool

    class Config:
        from_attributes = True

@router.get("/meters", response_model=List[UtilityMeterResponse])
def get_utility_meters(
    utility_type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.UTILITIES_VIEW))
):
    query = db.query(UtilityMeter).filter(UtilityMeter.is_active == True)
    if utility_type:
        query = query.filter(UtilityMeter.utility_type == utility_type)
    return query.order_by(UtilityMeter.meter_code).all()

@router.get("/tariffs", response_model=List[UtilityTariffResponse])
def get_utility_tariffs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.UTILITIES_VIEW))
):
    return db.query(UtilityTariff).filter(UtilityTariff.is_active == True).order_by(UtilityTariff.utility_type).all()

@router.get("/readings", response_model=List[UtilityReadingResponse])
def get_utility_readings(
    meter_id: Optional[str] = None,
    production_run_id: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.UTILITIES_VIEW))
):
    query = db.query(UtilityReading)
    if meter_id:
        query = query.filter(UtilityReading.meter_id == meter_id)
    if production_run_id:
        query = query.filter(UtilityReading.production_run_id == production_run_id)
    if start_date:
        query = query.filter(UtilityReading.reading_date >= start_date)
    if end_date:
        query = query.filter(UtilityReading.reading_date <= end_date)

    readings = query.order_by(UtilityReading.reading_date.desc()).offset(offset).limit(limit).all()
    results = []
    for r in readings:
        meter = r.meter
        results.append(UtilityReadingResponse(
            id=r.id,
            plant_code=r.plant_code,
            meter_id=r.meter_id,
            meter_code=meter.meter_code if meter else None,
            meter_name=meter.meter_name if meter else None,
            utility_type=meter.utility_type if meter else None,
            production_run_id=r.production_run_id,
            reading_date=r.reading_date,
            start_reading=r.start_reading,
            end_reading=r.end_reading,
            quantity=r.quantity,
            uom=r.uom,
            tariff_rate=r.tariff_rate,
            total_cost=r.total_cost,
            allocation_method=r.allocation_method,
            source_type=r.source_type,
            status=r.status
        ))
    return results

@router.post("/readings", response_model=UtilityReadingResponse)
def create_utility_reading(
    payload: UtilityReadingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.UTILITIES_CREATE))
):
    from app.db.models.production import ProductionRun

    meter = db.query(UtilityMeter).filter(UtilityMeter.id == payload.meter_id).first()
    if not meter:
        raise HTTPException(status_code=404, detail="Utility meter not found")

    # Business Governance: Enforce period locking
    check_period_not_locked(db, payload.reading_date)

    # Referential check for production run if specified
    if payload.production_run_id:
        p_run = db.query(ProductionRun).filter(ProductionRun.id == payload.production_run_id).first()
        if not p_run:
            raise HTTPException(status_code=400, detail="Linked production_run_id does not exist")

    # Prevent duplicate reading for same meter and date (H-06)
    dup = db.query(UtilityReading).filter(
        UtilityReading.meter_id == meter.id,
        UtilityReading.reading_date == payload.reading_date,
        UtilityReading.production_run_id == payload.production_run_id
    ).first()
    if dup:
        raise HTTPException(status_code=400, detail=f"Reading for meter '{meter.meter_code}' on date '{payload.reading_date}' already exists (duplicate)")

    quantity = calculate_utility_quantity(
        start_reading=payload.start_reading,
        end_reading=payload.end_reading,
        direct_quantity=payload.direct_quantity,
        rollover_limit=meter.rollover_limit
    )

    reading_dt = datetime.combine(payload.reading_date, datetime.min.time(), tzinfo=timezone.utc)
    tariff = db.query(UtilityTariff).filter(
        UtilityTariff.utility_type == meter.utility_type,
        UtilityTariff.effective_from <= reading_dt,
        (UtilityTariff.effective_to == None) | (UtilityTariff.effective_to >= reading_dt)
    ).order_by(UtilityTariff.effective_from.desc()).first()

    tariff_rate = tariff.rate if tariff else Decimal("0.0000")
    total_cost = calculate_utility_cost(quantity, tariff_rate)

    reading = UtilityReading(
        plant_code="BOKARO",
        meter_id=meter.id,
        production_run_id=payload.production_run_id,
        reading_date=payload.reading_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        start_reading=payload.start_reading,
        end_reading=payload.end_reading,
        quantity=quantity,
        uom=meter.uom,
        tariff_rate=tariff_rate,
        total_cost=total_cost,
        allocation_method=payload.allocation_method,
        source_type=payload.source_type,
        status="DRAFT",
        approved_by=None,
        remarks=payload.remarks,
        created_by=current_user.username,
        updated_by=current_user.username
    )
    db.add(reading)
    db.flush()

    log_audit_event(
        db=db,
        action="CREATE",
        entity_type="UTILITY_READING",
        entity_id=reading.id,
        actor=current_user,
        after_state={"meter": meter.meter_code, "quantity": str(quantity), "cost": str(total_cost), "status": "DRAFT"},
        reason="Created draft utility consumption reading"
    )

    db.commit()
    db.refresh(reading)

    return UtilityReadingResponse(
        id=reading.id,
        plant_code=reading.plant_code,
        meter_id=reading.meter_id,
        meter_code=meter.meter_code,
        meter_name=meter.meter_name,
        utility_type=meter.utility_type,
        production_run_id=reading.production_run_id,
        reading_date=reading.reading_date,
        start_reading=reading.start_reading,
        end_reading=reading.end_reading,
        quantity=reading.quantity,
        uom=reading.uom,
        tariff_rate=reading.tariff_rate,
        total_cost=reading.total_cost,
        allocation_method=reading.allocation_method,
        source_type=reading.source_type,
        status=reading.status
    )

@router.post("/readings/{reading_id}/approve", response_model=UtilityReadingResponse)
def approve_utility_reading(
    reading_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.UTILITIES_APPROVE))
):
    reading = db.query(UtilityReading).filter(UtilityReading.id == reading_id).first()
    if not reading:
        raise HTTPException(status_code=404, detail="Utility reading not found")
    if reading.status == "APPROVED":
        raise HTTPException(status_code=400, detail="Utility reading is already approved")

    # Maker-checker control (H-06)
    if reading.created_by == current_user.username and not current_user.is_superuser:
        raise HTTPException(
            status_code=400,
            detail="Maker-checker violation: Utility reading cannot be approved by the user who recorded it"
        )

    check_period_not_locked(db, reading.reading_date)

    reading.status = "APPROVED"
    reading.approved_by = current_user.username
    reading.updated_by = current_user.username

    log_audit_event(
        db=db,
        action="APPROVE",
        entity_type="UTILITY_READING",
        entity_id=reading.id,
        actor=current_user,
        before_state={"status": "DRAFT"},
        after_state={"status": "APPROVED", "approved_by": current_user.username},
        reason="Approved utility reading"
    )

    db.commit()
    db.refresh(reading)

    meter = reading.meter
    return UtilityReadingResponse(
        id=reading.id,
        plant_code=reading.plant_code,
        meter_id=reading.meter_id,
        meter_code=meter.meter_code if meter else None,
        meter_name=meter.meter_name if meter else None,
        utility_type=meter.utility_type if meter else None,
        production_run_id=reading.production_run_id,
        reading_date=reading.reading_date,
        start_reading=reading.start_reading,
        end_reading=reading.end_reading,
        quantity=reading.quantity,
        uom=reading.uom,
        tariff_rate=reading.tariff_rate,
        total_cost=reading.total_cost,
        allocation_method=reading.allocation_method,
        source_type=reading.source_type,
        status=reading.status
    )

