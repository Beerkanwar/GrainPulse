from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import List, Optional
from decimal import Decimal
from datetime import datetime, date

from app.db.session import get_db
from app.db.models.inventory import InventoryLot, StockMovement, StockBalance
from app.db.models.masters import GrainType, StorageLocation
from app.db.models.user import User
from app.core.auth import get_current_user, require_permission
from app.core.rbac import PermissionEnum
from app.modules.inventory.service import (
    post_goods_receipt, issue_stock_to_production, post_stock_adjustment, reverse_stock_movement
)

router = APIRouter(prefix="/inventory", tags=["Inventory & Stock Ledger"])

class StockBalanceResponse(BaseModel):
    id: str
    plant_code: str
    grain_type_id: str
    grain_type_code: Optional[str] = None
    grain_type_name: Optional[str] = None
    location_id: str
    location_code: Optional[str] = None
    location_name: Optional[str] = None
    available_quantity_kg: Decimal
    quarantine_quantity_kg: Decimal
    rejected_quantity_kg: Decimal
    moving_weighted_average_cost: Decimal

    class Config:
        from_attributes = True

class InventoryLotResponse(BaseModel):
    id: str
    lot_code: str
    grain_type_id: str
    grain_type_name: Optional[str] = None
    location_id: Optional[str] = None
    initial_quantity_kg: Decimal
    current_quantity_kg: Decimal
    landed_cost_per_kg: Decimal
    status: str
    created_at: datetime

    class Config:
        from_attributes = True

class StockMovementResponse(BaseModel):
    id: str
    movement_number: str
    movement_type: str
    grain_type_id: str
    grain_type_name: Optional[str] = None
    lot_id: Optional[str] = None
    from_location_id: Optional[str] = None
    to_location_id: Optional[str] = None
    quantity_kg: Decimal
    unit_cost: Decimal
    total_cost: Decimal
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    posted_at: datetime
    posted_by: str
    reason: Optional[str] = None

    class Config:
        from_attributes = True

class PostReceiptRequest(BaseModel):
    location_id: Optional[str] = None

class IssueStockRequest(BaseModel):
    grain_type_id: str
    location_id: str
    quantity_kg: Decimal
    run_id: str
    lot_id: Optional[str] = None
    reason: Optional[str] = None

class StockAdjustmentRequest(BaseModel):
    grain_type_id: str
    location_id: str
    adjustment_type: str # GAIN or LOSS
    quantity_kg: Decimal
    reason: str
    unit_cost: Optional[Decimal] = None

class ReversalRequest(BaseModel):
    reason: str

@router.get("/balances", response_model=List[StockBalanceResponse])
def get_stock_balances(
    grain_type_id: Optional[str] = None,
    location_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.INVENTORY_VIEW))
):
    query = db.query(StockBalance)
    if grain_type_id:
        query = query.filter(StockBalance.grain_type_id == grain_type_id)
    if location_id:
        query = query.filter(StockBalance.location_id == location_id)

    balances = query.all()
    results = []
    for b in balances:
        grain = db.query(GrainType).filter(GrainType.id == b.grain_type_id).first()
        loc = db.query(StorageLocation).filter(StorageLocation.id == b.location_id).first()
        results.append(StockBalanceResponse(
            id=b.id,
            plant_code=b.plant_code,
            grain_type_id=b.grain_type_id,
            grain_type_code=grain.code if grain else None,
            grain_type_name=grain.name if grain else None,
            location_id=b.location_id,
            location_code=loc.code if loc else None,
            location_name=loc.name if loc else None,
            available_quantity_kg=b.available_quantity_kg,
            quarantine_quantity_kg=b.quarantine_quantity_kg,
            rejected_quantity_kg=b.rejected_quantity_kg,
            moving_weighted_average_cost=b.moving_weighted_average_cost
        ))
    return results

@router.get("/lots", response_model=List[InventoryLotResponse])
def get_inventory_lots(
    grain_type_id: Optional[str] = None,
    status_filter: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.INVENTORY_VIEW))
):
    query = db.query(InventoryLot)
    if grain_type_id:
        query = query.filter(InventoryLot.grain_type_id == grain_type_id)
    if status_filter:
        query = query.filter(InventoryLot.status == status_filter)

    lots = query.order_by(InventoryLot.created_at.desc()).offset(offset).limit(limit).all()
    results = []
    for lot in lots:
        grain = db.query(GrainType).filter(GrainType.id == lot.grain_type_id).first()
        results.append(InventoryLotResponse(
            id=lot.id,
            lot_code=lot.lot_code,
            grain_type_id=lot.grain_type_id,
            grain_type_name=grain.name if grain else None,
            location_id=lot.location_id,
            initial_quantity_kg=lot.initial_quantity_kg,
            current_quantity_kg=lot.current_quantity_kg,
            landed_cost_per_kg=lot.landed_cost_per_kg,
            status=lot.status,
            created_at=lot.created_at
        ))
    return results

@router.get("/movements", response_model=List[StockMovementResponse])
def get_stock_movements(
    movement_type: Optional[str] = None,
    grain_type_id: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.INVENTORY_VIEW))
):
    query = db.query(StockMovement)
    if movement_type:
        query = query.filter(StockMovement.movement_type == movement_type)
    if grain_type_id:
        query = query.filter(StockMovement.grain_type_id == grain_type_id)

    movements = query.order_by(StockMovement.posted_at.desc()).offset(offset).limit(limit).all()
    results = []
    for m in movements:
        grain = db.query(GrainType).filter(GrainType.id == m.grain_type_id).first()
        results.append(StockMovementResponse(
            id=m.id,
            movement_number=m.movement_number,
            movement_type=m.movement_type,
            grain_type_id=m.grain_type_id,
            grain_type_name=grain.name if grain else None,
            lot_id=m.lot_id,
            from_location_id=m.from_location_id,
            to_location_id=m.to_location_id,
            quantity_kg=m.quantity_kg,
            unit_cost=m.unit_cost,
            total_cost=m.total_cost,
            reference_type=m.reference_type,
            reference_id=m.reference_id,
            posted_at=m.posted_at,
            posted_by=m.posted_by,
            reason=m.reason
        ))
    return results

@router.post("/post-receipt/{receipt_id}", response_model=StockMovementResponse)
def post_receipt_endpoint(
    receipt_id: str,
    payload: PostReceiptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.INVENTORY_POST_RECEIPT))
):
    movement = post_goods_receipt(
        db=db,
        receipt_id=receipt_id,
        location_id=payload.location_id,
        user=current_user
    )
    grain = db.query(GrainType).filter(GrainType.id == movement.grain_type_id).first()
    return StockMovementResponse(
        id=movement.id,
        movement_number=movement.movement_number,
        movement_type=movement.movement_type,
        grain_type_id=movement.grain_type_id,
        grain_type_name=grain.name if grain else None,
        lot_id=movement.lot_id,
        from_location_id=movement.from_location_id,
        to_location_id=movement.to_location_id,
        quantity_kg=movement.quantity_kg,
        unit_cost=movement.unit_cost,
        total_cost=movement.total_cost,
        reference_type=movement.reference_type,
        reference_id=movement.reference_id,
        posted_at=movement.posted_at,
        posted_by=movement.posted_by,
        reason=movement.reason
    )

@router.post("/adjustments", response_model=StockMovementResponse)
def create_stock_adjustment(
    payload: StockAdjustmentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.INVENTORY_ADJUST_STOCK))
):
    movement = post_stock_adjustment(
        db=db,
        grain_type_id=payload.grain_type_id,
        location_id=payload.location_id,
        adjustment_type=payload.adjustment_type,
        quantity_kg=payload.quantity_kg,
        reason=payload.reason,
        user=current_user,
        unit_cost=payload.unit_cost
    )
    grain = db.query(GrainType).filter(GrainType.id == movement.grain_type_id).first()
    return StockMovementResponse(
        id=movement.id,
        movement_number=movement.movement_number,
        movement_type=movement.movement_type,
        grain_type_id=movement.grain_type_id,
        grain_type_name=grain.name if grain else None,
        lot_id=movement.lot_id,
        from_location_id=movement.from_location_id,
        to_location_id=movement.to_location_id,
        quantity_kg=movement.quantity_kg,
        unit_cost=movement.unit_cost,
        total_cost=movement.total_cost,
        reference_type=movement.reference_type,
        reference_id=movement.reference_id,
        posted_at=movement.posted_at,
        posted_by=movement.posted_by,
        reason=movement.reason
    )

@router.post("/movements/{movement_id}/reverse", response_model=StockMovementResponse)
def reverse_movement_endpoint(
    movement_id: str,
    payload: ReversalRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.INVENTORY_RECORD_MOVEMENT))
):
    rev_movement = reverse_stock_movement(
        db=db,
        movement_id=movement_id,
        reason=payload.reason,
        user=current_user
    )
    grain = db.query(GrainType).filter(GrainType.id == rev_movement.grain_type_id).first()
    return StockMovementResponse(
        id=rev_movement.id,
        movement_number=rev_movement.movement_number,
        movement_type=rev_movement.movement_type,
        grain_type_id=rev_movement.grain_type_id,
        grain_type_name=grain.name if grain else None,
        lot_id=rev_movement.lot_id,
        from_location_id=rev_movement.from_location_id,
        to_location_id=rev_movement.to_location_id,
        quantity_kg=rev_movement.quantity_kg,
        unit_cost=rev_movement.unit_cost,
        total_cost=rev_movement.total_cost,
        reference_type=rev_movement.reference_type,
        reference_id=rev_movement.reference_id,
        posted_at=rev_movement.posted_at,
        posted_by=rev_movement.posted_by,
        reason=rev_movement.reason
    )

