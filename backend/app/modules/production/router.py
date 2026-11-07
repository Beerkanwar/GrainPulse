from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import List, Optional
from decimal import Decimal
from datetime import datetime, date, timezone

from app.db.session import get_db
from app.db.models.production import (
    ProductionRun, ProductionInput, ProductionOutput, DdgsRecord
)
from app.db.models.masters import Product, GrainType, InputItem, InputRate, StorageLocation
from app.db.models.user import User
from app.core.auth import get_current_user, require_permission
from app.core.rbac import PermissionEnum
from app.modules.production.service import calculate_production_output_volumes
from app.modules.inventory.service import get_or_create_stock_balance
from app.db.models.inventory import StockBalance, StockMovement, InventoryLot
from app.modules.audit.service import log_audit_event
from app.core.governance import check_period_not_locked

router = APIRouter(prefix="/production-runs", tags=["Production Management"])

class ProductionInputCreate(BaseModel):
    input_type: str # GRAIN, ENZYME, YEAST, NUTRIENT, CHEMICAL, ANTIFOAM, OTHER
    grain_type_id: Optional[str] = None
    item_id: Optional[str] = None
    lot_id: Optional[str] = None
    quantity: Decimal
    uom: str = "KG"
    unit_cost: Optional[Decimal] = None
    source_movement_id: Optional[str] = None
    is_unallocated_lot: bool = False

class ProductionOutputCreate(BaseModel):
    product_id: str
    observed_volume_l: Optional[Decimal] = None
    temperature_c: Decimal = Decimal("20.0")
    density: Optional[Decimal] = None
    abv_percent: Optional[Decimal] = None
    standard_volume_l: Decimal
    saleable_standard_volume_l: Decimal
    rejected_standard_volume_l: Decimal = Decimal("0.0000")
    sample_id: Optional[str] = None

class DdgsRecordCreate(BaseModel):
    quantity_kg: Decimal
    moisture_pct: Decimal = Decimal("10.0")
    storage_location_id: Optional[str] = None
    saleable_stock_kg: Optional[Decimal] = None
    remarks: Optional[str] = None

class ProductionRunCreate(BaseModel):
    production_date: date
    shift_code: str # A, B, C
    start_time: datetime
    end_time: datetime
    product_id: str
    process_area: str = "Distillery & Fermentation Unit"
    supervisor_name: str
    source_record_id: Optional[str] = None
    downtime_hours: Decimal = Decimal("0.0")
    downtime_reason: Optional[str] = None
    remarks: Optional[str] = None
    inputs: List[ProductionInputCreate] = []
    outputs: List[ProductionOutputCreate] = []
    ddgs: Optional[DdgsRecordCreate] = None

class ProductionInputResponse(BaseModel):
    id: str
    input_type: str
    grain_type_id: Optional[str] = None
    grain_type_name: Optional[str] = None
    item_id: Optional[str] = None
    item_name: Optional[str] = None
    lot_id: Optional[str] = None
    quantity: Decimal
    uom: str
    unit_cost: Decimal
    total_cost: Decimal
    is_unallocated_lot: bool

    class Config:
        from_attributes = True

class ProductionOutputResponse(BaseModel):
    id: str
    product_id: str
    product_name: Optional[str] = None
    observed_volume_l: Optional[Decimal] = None
    temperature_c: Decimal
    abv_percent: Optional[Decimal] = None
    standard_volume_l: Decimal
    saleable_standard_volume_l: Decimal
    rejected_standard_volume_l: Decimal
    saleable_kl: Decimal
    saleable_klaa: Optional[Decimal] = None
    qc_status: str

    class Config:
        from_attributes = True

class ProductionRunResponse(BaseModel):
    id: str
    run_number: str
    plant_code: str
    production_date: date
    shift_code: str
    start_time: datetime
    end_time: datetime
    product_id: str
    product_name: Optional[str] = None
    process_area: str
    status: str
    supervisor_name: str
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    source_record_id: Optional[str] = None
    downtime_hours: Decimal
    downtime_reason: Optional[str] = None
    remarks: Optional[str] = None
    inputs: List[ProductionInputResponse] = []
    outputs: List[ProductionOutputResponse] = []
    ddgs_quantity_kg: Optional[Decimal] = None

    class Config:
        from_attributes = True

def _build_run_response(run: ProductionRun, db: Session) -> ProductionRunResponse:
    inputs_resp = []
    for inp in run.inputs:
        g_name = inp.grain_type.name if inp.grain_type else None
        i_name = inp.item.name if inp.item else None
        inputs_resp.append(ProductionInputResponse(
            id=inp.id,
            input_type=inp.input_type,
            grain_type_id=inp.grain_type_id,
            grain_type_name=g_name,
            item_id=inp.item_id,
            item_name=i_name,
            lot_id=inp.lot_id,
            quantity=inp.quantity,
            uom=inp.uom,
            unit_cost=inp.unit_cost,
            total_cost=inp.total_cost,
            is_unallocated_lot=inp.is_unallocated_lot
        ))

    outputs_resp = []
    for out in run.outputs:
        p_name = out.product.name if out.product else None
        outputs_resp.append(ProductionOutputResponse(
            id=out.id,
            product_id=out.product_id,
            product_name=p_name,
            observed_volume_l=out.observed_volume_l,
            temperature_c=out.temperature_c,
            abv_percent=out.abv_percent,
            standard_volume_l=out.standard_volume_l,
            saleable_standard_volume_l=out.saleable_standard_volume_l,
            rejected_standard_volume_l=out.rejected_standard_volume_l,
            saleable_kl=out.saleable_kl,
            saleable_klaa=out.saleable_klaa,
            qc_status=out.qc_status
        ))

    ddgs_qty = run.ddgs_records[0].quantity_kg if run.ddgs_records else None

    return ProductionRunResponse(
        id=run.id,
        run_number=run.run_number,
        plant_code=run.plant_code,
        production_date=run.production_date,
        shift_code=run.shift_code,
        start_time=run.start_time,
        end_time=run.end_time,
        product_id=run.product_id,
        product_name=run.product.name if run.product else None,
        process_area=run.process_area,
        status=run.status,
        supervisor_name=run.supervisor_name,
        approved_by=run.approved_by,
        approved_at=run.approved_at,
        source_record_id=run.source_record_id,
        downtime_hours=run.downtime_hours,
        downtime_reason=run.downtime_reason,
        remarks=run.remarks,
        inputs=inputs_resp,
        outputs=outputs_resp,
        ddgs_quantity_kg=ddgs_qty
    )

@router.get("", response_model=List[ProductionRunResponse])
def get_production_runs(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    shift_code: Optional[str] = None,
    status_filter: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.PRODUCTION_VIEW))
):
    query = db.query(ProductionRun)
    if start_date:
        query = query.filter(ProductionRun.production_date >= start_date)
    if end_date:
        query = query.filter(ProductionRun.production_date <= end_date)
    if shift_code:
        query = query.filter(ProductionRun.shift_code == shift_code)
    if status_filter:
        query = query.filter(ProductionRun.status == status_filter)

    runs = query.order_by(ProductionRun.production_date.desc(), ProductionRun.shift_code.asc()).offset(offset).limit(limit).all()
    return [_build_run_response(r, db) for r in runs]

@router.get("/{run_id}", response_model=ProductionRunResponse)
def get_production_run_by_id(
    run_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.PRODUCTION_VIEW))
):
    run = db.query(ProductionRun).filter(ProductionRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Production run not found")
    return _build_run_response(run, db)

@router.post("", response_model=ProductionRunResponse)
def create_production_run(
    payload: ProductionRunCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.PRODUCTION_CREATE))
):
    # Business Governance: Enforce period locking
    check_period_not_locked(db, payload.production_date)

    # Validate temporal sequencing and product existence (H-04)
    if payload.start_time >= payload.end_time:
        raise HTTPException(status_code=400, detail="start_time must be strictly before end_time")

    product = db.query(Product).filter(Product.id == payload.product_id).first()
    if not product:
        raise HTTPException(status_code=400, detail="Invalid product_id: product does not exist")

    for out in payload.outputs:
        if out.standard_volume_l <= Decimal("0"):
            raise HTTPException(status_code=400, detail="Output standard_volume_l must be strictly greater than zero")

    now_utc = datetime.now(timezone.utc)
    date_str = payload.production_date.strftime("%Y%m%d")
    count = db.query(ProductionRun).filter(ProductionRun.production_date == payload.production_date).count() + 1
    run_number = f"RUN-{date_str}-{payload.shift_code}-{count:02d}"

    run = ProductionRun(
        run_number=run_number,
        plant_code="BOKARO",
        production_date=payload.production_date,
        shift_code=payload.shift_code,
        start_time=payload.start_time,
        end_time=payload.end_time,
        product_id=payload.product_id,
        process_area=payload.process_area,
        status="DRAFT",
        supervisor_name=payload.supervisor_name,
        source_record_id=payload.source_record_id,
        downtime_hours=payload.downtime_hours,
        downtime_reason=payload.downtime_reason,
        remarks=payload.remarks,
        created_by=current_user.username,
        updated_by=current_user.username
    )
    db.add(run)
    db.flush()

    # Add Inputs with automated grain costing and inventory issue linking (C-03, H-04)
    for inp in payload.inputs:
        cost_unit = inp.unit_cost or Decimal("0")
        src_mov_id = inp.source_movement_id

        if inp.input_type == "GRAIN":
            g_id = inp.grain_type_id
            lot = None
            if inp.lot_id:
                lot = db.query(InventoryLot).filter(InventoryLot.id == inp.lot_id).first()
                if lot and not g_id:
                    g_id = lot.grain_type_id

            loc = db.query(StorageLocation).filter(StorageLocation.plant_code == "BOKARO", StorageLocation.active == True).first()
            loc_id = loc.id if loc else None
            balance = get_or_create_stock_balance(db, g_id, loc_id) if g_id and loc_id else None

            if cost_unit == Decimal("0"):
                if lot and lot.landed_cost_per_kg > Decimal("0"):
                    cost_unit = lot.landed_cost_per_kg
                elif balance and balance.moving_weighted_average_cost > Decimal("0"):
                    cost_unit = balance.moving_weighted_average_cost

            # Automatically decrement inventory and link stock movement if not already linked (C-03)
            if not src_mov_id and g_id and loc_id and balance and balance.available_quantity_kg >= inp.quantity:
                balance.available_quantity_kg -= inp.quantity
                if lot and lot.current_quantity_kg >= inp.quantity:
                    lot.current_quantity_kg -= inp.quantity
                    if lot.current_quantity_kg == Decimal("0"):
                        lot.status = "DEPLETED"

                mov_count = db.query(StockMovement).count() + 1
                mov_num = f"MOV-ISS-{now_utc.year}-{now_utc.strftime('%m%d%H%M%S')}-{mov_count:04d}"
                mov = StockMovement(
                    movement_number=mov_num,
                    plant_code="BOKARO",
                    movement_type="ISSUE_PRODUCTION",
                    grain_type_id=g_id,
                    lot_id=lot.id if lot else None,
                    from_location_id=loc_id,
                    quantity_kg=inp.quantity,
                    unit_cost=cost_unit,
                    total_cost=(inp.quantity * cost_unit).quantize(Decimal("0.01")),
                    reference_type="PRODUCTION_RUN",
                    reference_id=run.run_number,
                    posted_at=now_utc,
                    posted_by=current_user.username,
                    reason=f"Issued grain to production run {run.run_number}"
                )
                db.add(mov)
                db.flush()
                src_mov_id = mov.id

        elif cost_unit == Decimal("0") and inp.item_id:
            rate_obj = db.query(InputRate).filter(
                InputRate.item_id == inp.item_id,
                InputRate.effective_from <= now_utc
            ).order_by(InputRate.effective_from.desc()).first()
            if rate_obj:
                cost_unit = rate_obj.rate

        tot_cost = (inp.quantity * cost_unit).quantize(Decimal("0.01"))
        db.add(ProductionInput(
            run_id=run.id,
            input_type=inp.input_type,
            grain_type_id=inp.grain_type_id,
            item_id=inp.item_id,
            lot_id=inp.lot_id,
            quantity=inp.quantity,
            uom=inp.uom,
            unit_cost=cost_unit,
            total_cost=tot_cost,
            source_movement_id=src_mov_id,
            is_unallocated_lot=inp.is_unallocated_lot
        ))

    # Add Outputs (Default QC status to PENDING per H-05)
    for out in payload.outputs:
        saleable_kl, saleable_klaa = calculate_production_output_volumes(
            standard_volume_l=out.standard_volume_l,
            saleable_standard_volume_l=out.saleable_standard_volume_l,
            rejected_standard_volume_l=out.rejected_standard_volume_l,
            abv_percent=out.abv_percent
        )
        db.add(ProductionOutput(
            run_id=run.id,
            product_id=out.product_id,
            observed_volume_l=out.observed_volume_l,
            temperature_c=out.temperature_c,
            density=out.density,
            abv_percent=out.abv_percent,
            standard_volume_l=out.standard_volume_l,
            saleable_standard_volume_l=out.saleable_standard_volume_l,
            rejected_standard_volume_l=out.rejected_standard_volume_l,
            saleable_kl=saleable_kl,
            saleable_klaa=saleable_klaa,
            sample_id=out.sample_id,
            qc_status="PENDING"
        ))

    # Add DDGS Record if specified
    if payload.ddgs:
        db.add(DdgsRecord(
            run_id=run.id,
            quantity_kg=payload.ddgs.quantity_kg,
            moisture_pct=payload.ddgs.moisture_pct,
            storage_location_id=payload.ddgs.storage_location_id,
            saleable_stock_kg=payload.ddgs.saleable_stock_kg or payload.ddgs.quantity_kg,
            remarks=payload.ddgs.remarks
        ))

    log_audit_event(
        db=db,
        action="CREATE",
        entity_type="PRODUCTION_RUN",
        entity_id=run.id,
        actor=current_user,
        after_state={"run_number": run.run_number, "shift": run.shift_code},
        reason="Created production shift run draft"
    )

    db.commit()
    db.refresh(run)
    return _build_run_response(run, db)

@router.post("/{run_id}/submit", response_model=ProductionRunResponse)
def submit_production_run(
    run_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.PRODUCTION_SUBMIT))
):
    run = db.query(ProductionRun).filter(ProductionRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Production run not found")
    if run.status != "DRAFT":
        raise HTTPException(status_code=400, detail=f"Cannot submit run with status '{run.status}'")

    run.status = "SUBMITTED"
    run.updated_by = current_user.username

    log_audit_event(
        db=db,
        action="SUBMIT",
        entity_type="PRODUCTION_RUN",
        entity_id=run.id,
        actor=current_user,
        before_state={"status": "DRAFT"},
        after_state={"status": "SUBMITTED"},
        reason="Submitted production run for Plant Head approval"
    )
    db.commit()
    db.refresh(run)
    return _build_run_response(run, db)

@router.post("/{run_id}/approve", response_model=ProductionRunResponse)
def approve_production_run(
    run_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.PRODUCTION_APPROVE))
):
    from app.modules.costing.service import execute_production_costing

    run = db.query(ProductionRun).filter(ProductionRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Production run not found")
    if run.status != "SUBMITTED":
        raise HTTPException(status_code=400, detail=f"Cannot approve run with status '{run.status}'. Must be SUBMITTED.")

    # Business Governance: Enforce period locking
    check_period_not_locked(db, run.production_date)

    now_utc = datetime.now(timezone.utc)
    run.status = "APPROVED"
    run.approved_by = current_user.username
    run.approved_at = now_utc
    run.updated_by = current_user.username

    log_audit_event(
        db=db,
        action="APPROVE",
        entity_type="PRODUCTION_RUN",
        entity_id=run.id,
        actor=current_user,
        before_state={"status": "SUBMITTED"},
        after_state={"status": "APPROVED", "approved_by": current_user.username},
        reason="Approved production run"
    )

    # Automatically trigger cost calculation engine
    execute_production_costing(db, run.id, current_user)

    db.commit()
    db.refresh(run)
    return _build_run_response(run, db)

