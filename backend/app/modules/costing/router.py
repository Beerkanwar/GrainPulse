from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import List, Optional
from decimal import Decimal
from datetime import datetime, date, timezone

from app.db.session import get_db
from app.db.models.costing import CostCalculation, CostPolicyVersion, PeriodLock
from app.db.models.production import ProductionRun
from app.db.models.user import User
from app.core.auth import get_current_user, require_permission
from app.core.rbac import PermissionEnum
from app.modules.costing.service import execute_production_costing
from app.modules.audit.service import log_audit_event
from app.core.governance import check_period_not_locked

router = APIRouter(prefix="/costing", tags=["Costing Engine & Policies"])

class CostCalculationResponse(BaseModel):
    id: str
    production_run_id: str
    run_number: Optional[str] = None
    calculation_date: date
    formula_version: str
    grain_cost: Decimal
    chemicals_cost: Decimal
    enzymes_cost: Decimal
    other_consumables_cost: Decimal
    direct_material_cost: Decimal
    steam_cost: Decimal
    electricity_cost: Decimal
    water_cost: Decimal
    boiler_fuel_cost: Decimal
    utility_cost: Decimal
    variable_manufacturing_cost: Decimal
    saleable_kl: Decimal
    saleable_klaa: Optional[Decimal] = None
    cost_per_kl: Optional[Decimal] = None
    cost_per_klaa: Optional[Decimal] = None
    grain_kg_per_kl: Optional[Decimal] = None
    grain_kg_per_klaa: Optional[Decimal] = None
    steam_kg_per_kl: Optional[Decimal] = None
    power_kwh_per_kl: Optional[Decimal] = None
    water_m3_per_kl: Optional[Decimal] = None
    completeness_status: str
    missing_inputs_reason: Optional[str] = None
    calculated_at: datetime

    class Config:
        from_attributes = True

class CostPolicyCreate(BaseModel):
    version_number: str
    effective_from: datetime
    include_freight: bool = True
    include_unloading: bool = True
    include_recoverable_gst: bool = False
    byproduct_credit_mode: str = "SEPARATE_CONTRIBUTION"
    mwa_valuation_enabled: bool = True
    description: Optional[str] = None

class CostPolicyResponse(CostPolicyCreate):
    id: str
    is_active: bool
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class PeriodLockCreate(BaseModel):
    period_start: date
    period_end: date
    period_name: str

class PeriodLockResponse(BaseModel):
    id: str
    period_start: date
    period_end: date
    period_name: str
    status: str
    locked_by: str
    locked_at: datetime
    reopened_by: Optional[str] = None
    reopened_at: Optional[datetime] = None
    reopen_reason: Optional[str] = None

    class Config:
        from_attributes = True

class PeriodReopenRequest(BaseModel):
    reopen_reason: str

@router.get("/runs/{run_id}", response_model=CostCalculationResponse)
def get_run_cost_calculation(
    run_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.COSTING_VIEW))
):
    calc = db.query(CostCalculation).filter(CostCalculation.production_run_id == run_id).first()
    if not calc:
        run = db.query(ProductionRun).filter(ProductionRun.id == run_id).first()
        if not run:
            raise HTTPException(status_code=404, detail="Production run not found")
        raise HTTPException(
            status_code=404,
            detail="Cost calculation not found for this production run. Please calculate cost via POST /costing/recalculate/{run_id}"
        )

    run = db.query(ProductionRun).filter(ProductionRun.id == run_id).first()
    return CostCalculationResponse(
        id=calc.id,
        production_run_id=calc.production_run_id,
        run_number=run.run_number if run else None,
        calculation_date=calc.calculation_date,
        formula_version=calc.formula_version,
        grain_cost=calc.grain_cost,
        chemicals_cost=calc.chemicals_cost,
        enzymes_cost=calc.enzymes_cost,
        other_consumables_cost=calc.other_consumables_cost,
        direct_material_cost=calc.direct_material_cost,
        steam_cost=calc.steam_cost,
        electricity_cost=calc.electricity_cost,
        water_cost=calc.water_cost,
        boiler_fuel_cost=calc.boiler_fuel_cost,
        utility_cost=calc.utility_cost,
        variable_manufacturing_cost=calc.variable_manufacturing_cost,
        saleable_kl=calc.saleable_kl,
        saleable_klaa=calc.saleable_klaa,
        cost_per_kl=calc.cost_per_kl,
        cost_per_klaa=calc.cost_per_klaa,
        grain_kg_per_kl=calc.grain_kg_per_kl,
        grain_kg_per_klaa=calc.grain_kg_per_klaa,
        steam_kg_per_kl=calc.steam_kg_per_kl,
        power_kwh_per_kl=calc.power_kwh_per_kl,
        water_m3_per_kl=calc.water_m3_per_kl,
        completeness_status=calc.completeness_status,
        missing_inputs_reason=calc.missing_inputs_reason,
        calculated_at=calc.calculated_at
    )

@router.post("/recalculate/{run_id}", response_model=CostCalculationResponse)
def recalculate_cost(
    run_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.COSTING_APPROVE_POLICY))
):
    run = db.query(ProductionRun).filter(ProductionRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Production run not found")

    # Business Governance: Enforce period locking
    check_period_not_locked(db, run.production_date)

    calc = execute_production_costing(db, run_id, current_user)
    db.commit()
    db.refresh(calc)
    run = db.query(ProductionRun).filter(ProductionRun.id == run_id).first()
    return CostCalculationResponse(
        id=calc.id,
        production_run_id=calc.production_run_id,
        run_number=run.run_number if run else None,
        calculation_date=calc.calculation_date,
        formula_version=calc.formula_version,
        grain_cost=calc.grain_cost,
        chemicals_cost=calc.chemicals_cost,
        enzymes_cost=calc.enzymes_cost,
        other_consumables_cost=calc.other_consumables_cost,
        direct_material_cost=calc.direct_material_cost,
        steam_cost=calc.steam_cost,
        electricity_cost=calc.electricity_cost,
        water_cost=calc.water_cost,
        boiler_fuel_cost=calc.boiler_fuel_cost,
        utility_cost=calc.utility_cost,
        variable_manufacturing_cost=calc.variable_manufacturing_cost,
        saleable_kl=calc.saleable_kl,
        saleable_klaa=calc.saleable_klaa,
        cost_per_kl=calc.cost_per_kl,
        cost_per_klaa=calc.cost_per_klaa,
        grain_kg_per_kl=calc.grain_kg_per_kl,
        grain_kg_per_klaa=calc.grain_kg_per_klaa,
        steam_kg_per_kl=calc.steam_kg_per_kl,
        power_kwh_per_kl=calc.power_kwh_per_kl,
        water_m3_per_kl=calc.water_m3_per_kl,
        completeness_status=calc.completeness_status,
        missing_inputs_reason=calc.missing_inputs_reason,
        calculated_at=calc.calculated_at
    )

@router.get("/policies", response_model=List[CostPolicyResponse])
def get_cost_policies(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.COSTING_VIEW))
):
    return db.query(CostPolicyVersion).order_by(CostPolicyVersion.effective_from.desc()).all()

@router.post("/policies", response_model=CostPolicyResponse)
def create_cost_policy(
    payload: CostPolicyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.COSTING_APPROVE_POLICY))
):
    existing = db.query(CostPolicyVersion).filter(CostPolicyVersion.version_number == payload.version_number).first()
    if existing:
        raise HTTPException(status_code=400, detail="Policy version number already exists")

    now_utc = datetime.now(timezone.utc)
    policy = CostPolicyVersion(
        plant_code="BOKARO",
        version_number=payload.version_number,
        effective_from=payload.effective_from,
        include_freight=payload.include_freight,
        include_unloading=payload.include_unloading,
        include_recoverable_gst=payload.include_recoverable_gst,
        byproduct_credit_mode=payload.byproduct_credit_mode,
        mwa_valuation_enabled=payload.mwa_valuation_enabled,
        is_active=True,
        approved_by=current_user.username,
        approved_at=now_utc,
        description=payload.description
    )
    db.add(policy)
    db.flush()

    log_audit_event(
        db=db,
        action="APPROVE_POLICY",
        entity_type="COST_POLICY",
        entity_id=policy.id,
        actor=current_user,
        after_state={"version": policy.version_number},
        reason="Approved new cost policy version"
    )

    db.commit()
    db.refresh(policy)
    return policy

@router.get("/period-locks", response_model=List[PeriodLockResponse])
def get_period_locks(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.COSTING_VIEW))
):
    return db.query(PeriodLock).order_by(PeriodLock.period_end.desc()).all()

@router.post("/period-locks", response_model=PeriodLockResponse)
def lock_period(
    payload: PeriodLockCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.PERIOD_LOCK))
):
    if payload.period_start > payload.period_end:
        raise HTTPException(status_code=400, detail="period_start must be on or before period_end")

    # Reject overlapping active locks (H-13)
    overlap = db.query(PeriodLock).filter(
        PeriodLock.status == "LOCKED",
        PeriodLock.period_start <= payload.period_end,
        PeriodLock.period_end >= payload.period_start
    ).first()
    if overlap:
        raise HTTPException(
            status_code=400,
            detail=f"Requested period [{payload.period_start} to {payload.period_end}] overlaps with active lock '{overlap.period_name}' [{overlap.period_start} to {overlap.period_end}]"
        )

    now_utc = datetime.now(timezone.utc)
    lock = PeriodLock(
        plant_code="BOKARO",
        period_start=payload.period_start,
        period_end=payload.period_end,
        period_name=payload.period_name,
        status="LOCKED",
        locked_by=current_user.username,
        locked_at=now_utc
    )
    db.add(lock)
    db.flush()

    log_audit_event(
        db=db,
        action="LOCK",
        entity_type="PERIOD_LOCK",
        entity_id=lock.id,
        actor=current_user,
        after_state={"period": lock.period_name, "start": str(lock.period_start), "end": str(lock.period_end)},
        reason="Locked reporting period"
    )

    db.commit()
    db.refresh(lock)
    return lock

@router.post("/period-locks/{lock_id}/reopen", response_model=PeriodLockResponse)
def reopen_period(
    lock_id: str,
    payload: PeriodReopenRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.PERIOD_REOPEN))
):
    lock = db.query(PeriodLock).filter(PeriodLock.id == lock_id).first()
    if not lock:
        raise HTTPException(status_code=404, detail="Period lock not found")

    if lock.status != "LOCKED":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot reopen period in '{lock.status}' status. Only LOCKED periods can be reopened (H-13)."
        )

    # Dual control / maker-checker enforcement (H-13)
    if lock.locked_by == current_user.username and not current_user.is_superuser:
        raise HTTPException(
            status_code=400,
            detail="Maker-checker violation: A locked period cannot be reopened by the user who locked it"
        )

    if not payload.reopen_reason or len(payload.reopen_reason.strip()) < 5:
        raise HTTPException(
            status_code=400,
            detail="A substantive business reason of at least 5 characters is mandatory for reopening"
        )

    now_utc = datetime.now(timezone.utc)
    lock.status = "REOPENED"
    lock.reopened_by = current_user.username
    lock.reopened_at = now_utc
    lock.reopen_reason = payload.reopen_reason

    log_audit_event(
        db=db,
        action="REOPEN",
        entity_type="PERIOD_LOCK",
        entity_id=lock.id,
        actor=current_user,
        after_state={"status": "REOPENED", "reopen_reason": payload.reopen_reason},
        reason="Reopened locked period"
    )

    db.commit()
    db.refresh(lock)
    return lock

