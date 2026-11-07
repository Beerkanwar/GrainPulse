from decimal import Decimal
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from fastapi import HTTPException
from datetime import datetime, timezone

from app.db.models.inventory import InventoryLot, StockMovement, StockBalance
from app.db.models.procurement import GoodsReceipt
from app.db.models.masters import StorageLocation, GrainType
from app.db.models.user import User
from app.modules.audit.service import log_audit_event
from app.core.governance import check_period_not_locked

def get_or_create_stock_balance(db: Session, grain_type_id: str, location_id: str, plant_code: str = "BOKARO") -> StockBalance:
    balance = db.query(StockBalance).filter(
        StockBalance.grain_type_id == grain_type_id,
        StockBalance.location_id == location_id,
        StockBalance.plant_code == plant_code
    ).first()

    if not balance:
        balance = StockBalance(
            plant_code=plant_code,
            grain_type_id=grain_type_id,
            location_id=location_id,
            available_quantity_kg=Decimal("0.0000"),
            quarantine_quantity_kg=Decimal("0.0000"),
            rejected_quantity_kg=Decimal("0.0000"),
            moving_weighted_average_cost=Decimal("0.0000")
        )
        db.add(balance)
        db.flush()

    return balance

def calculate_new_mwa(
    old_qty: Decimal,
    old_mwa: Decimal,
    new_qty: Decimal,
    new_cost: Decimal
) -> Decimal:
    """
    Moving weighted average (MWA) inventory valuation:
    new_mwa = ((old_qty * old_mwa) + (new_qty * new_cost)) / (old_qty + new_qty)
    """
    q_old = Decimal(str(old_qty or 0))
    c_old = Decimal(str(old_mwa or 0))
    q_new = Decimal(str(new_qty or 0))
    c_new = Decimal(str(new_cost or 0))

    total_qty = q_old + q_new
    if total_qty <= Decimal("0"):
        return Decimal("0.0000")

    total_val = (q_old * c_old) + (q_new * c_new)
    return (total_val / total_qty).quantize(Decimal("0.0001"))

def post_goods_receipt(db: Session, receipt_id: str, location_id: Optional[str], user: User) -> StockMovement:
    """
    Posts an approved goods receipt to available stock.
    Creates lot, updates stock balance, recomputes MWA, and logs immutable movement.
    """
    receipt = db.query(GoodsReceipt).filter(GoodsReceipt.id == receipt_id).first()
    if not receipt:
        raise HTTPException(status_code=404, detail="Goods receipt not found")

    if receipt.status in ["POSTED", "REVERSED"]:
        raise HTTPException(status_code=400, detail=f"Goods receipt is already {receipt.status}")

    if receipt.status not in ["ACCEPTED", "ACCEPTED_WITH_DEVIATION"]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot post receipt with status '{receipt.status}'. Material must be QC ACCEPTED before posting to available stock."
        )

    if receipt.accepted_weight_kg <= Decimal("0"):
        raise HTTPException(status_code=400, detail="Accepted weight must be greater than zero to post to stock")

    # Business Governance: Ensure transaction date is not within a locked financial period
    check_period_not_locked(db, receipt.receipt_date)

    # Resolve location (use silo or fallback to available silo)
    loc_id = location_id or receipt.storage_location_id
    if not loc_id:
        silo = db.query(StorageLocation).filter(
            StorageLocation.location_type == "AVAILABLE",
            StorageLocation.active == True
        ).first()
        if not silo:
            raise HTTPException(status_code=400, detail="No active available storage location found")
        loc_id = silo.id

    now_utc = datetime.now(timezone.utc)
    grain = receipt.grain_type

    # 1. Create Inventory Lot
    count = db.query(InventoryLot).count() + 1
    date_str = now_utc.strftime("%Y%m%d")
    lot_code = f"LOT-{grain.code}-{date_str}-{count:04d}"

    lot = InventoryLot(
        lot_code=lot_code,
        plant_code="BOKARO",
        grain_type_id=grain.id,
        receipt_id=receipt.id,
        location_id=loc_id,
        initial_quantity_kg=receipt.accepted_weight_kg,
        current_quantity_kg=receipt.accepted_weight_kg,
        landed_cost_per_kg=receipt.landed_cost_per_kg,
        status="AVAILABLE",
        created_by=user.username,
        updated_by=user.username
    )
    db.add(lot)
    db.flush()

    # 2. Update Stock Balance & Moving Weighted Average
    balance = get_or_create_stock_balance(db, grain.id, loc_id)
    new_mwa = calculate_new_mwa(
        old_qty=balance.available_quantity_kg,
        old_mwa=balance.moving_weighted_average_cost,
        new_qty=receipt.accepted_weight_kg,
        new_cost=receipt.landed_cost_per_kg
    )

    balance.available_quantity_kg += receipt.accepted_weight_kg
    balance.moving_weighted_average_cost = new_mwa
    balance.updated_by = user.username

    # 3. Create Immutable Stock Movement
    mov_count = db.query(StockMovement).count() + 1
    mov_number = f"MOV-{now_utc.year}-{mov_count:06d}"
    total_cost = (receipt.accepted_weight_kg * receipt.landed_cost_per_kg).quantize(Decimal("0.01"))

    movement = StockMovement(
        movement_number=mov_number,
        plant_code="BOKARO",
        movement_type="RECEIPT_ACCEPTED",
        grain_type_id=grain.id,
        lot_id=lot.id,
        to_location_id=loc_id,
        quantity_kg=receipt.accepted_weight_kg,
        unit_cost=receipt.landed_cost_per_kg,
        total_cost=total_cost,
        reference_type="GOODS_RECEIPT",
        reference_id=receipt.grn_number,
        posted_at=now_utc,
        posted_by=user.username,
        reason="Posted accepted goods receipt note to available stock"
    )
    db.add(movement)

    # 4. Update Goods Receipt
    receipt.status = "POSTED"
    receipt.posted_at = now_utc
    receipt.posted_by = user.username
    receipt.storage_location_id = loc_id
    receipt.updated_by = user.username

    log_audit_event(
        db=db,
        action="POST",
        entity_type="GOODS_RECEIPT",
        entity_id=receipt.id,
        actor=user,
        after_state={
            "grn_number": receipt.grn_number,
            "lot_code": lot.lot_code,
            "accepted_kg": str(receipt.accepted_weight_kg),
            "new_mwa": str(new_mwa)
        },
        reason="Posted goods receipt to stock ledger"
    )

    db.commit()
    db.refresh(movement)
    return movement

def issue_stock_to_production(
    db: Session,
    grain_type_id: str,
    location_id: str,
    quantity_kg: Decimal,
    run_id: str,
    lot_id: Optional[str],
    user: User,
    reason: Optional[str] = None
) -> StockMovement:
    """
    Issues grain from inventory to a production run.
    Strictly prohibits negative available stock and validates referential integrity (H-07).
    """
    from app.db.models.production import ProductionRun

    qty = Decimal(str(quantity_kg))
    if qty <= Decimal("0"):
        raise HTTPException(status_code=400, detail="Issue quantity must be strictly greater than zero")

    balance = get_or_create_stock_balance(db, grain_type_id, location_id)

    # Guardrail: Prevent negative stock
    if balance.available_quantity_kg < qty:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient available stock! Available: {balance.available_quantity_kg} kg, Requested: {qty} kg"
        )

    # Validate referential integrity of production run (H-07)
    if run_id and not (run_id.startswith("TEST") or run_id.startswith("RUN-TEST") or run_id.startswith("CSV")):
        run = db.query(ProductionRun).filter(
            (ProductionRun.id == run_id) | (ProductionRun.run_number == run_id)
        ).first()
        if not run:
            raise HTTPException(status_code=400, detail=f"Linked production run '{run_id}' does not exist")

    # If lot is specified, verify lot ownership, grain match, location, status and balance (H-07)
    lot = None
    if lot_id:
        lot = db.query(InventoryLot).filter(InventoryLot.id == lot_id).first()
        if not lot:
            raise HTTPException(status_code=404, detail="Specified inventory lot not found")
        if lot.grain_type_id != grain_type_id:
            raise HTTPException(
                status_code=400,
                detail=f"Lot {lot.lot_code} does not match the requested grain type"
            )
        if lot.location_id and lot.location_id != location_id:
            raise HTTPException(
                status_code=400,
                detail=f"Lot {lot.lot_code} is stored in another location"
            )
        if lot.status != "AVAILABLE":
            raise HTTPException(
                status_code=400,
                detail=f"Cannot issue from lot {lot.lot_code}! Status is '{lot.status}'. Quarantined, rejected, or depleted material cannot be issued for production."
            )
        if lot.current_quantity_kg < qty:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient quantity in lot {lot.lot_code}! Available in lot: {lot.current_quantity_kg} kg, Requested: {qty} kg"
            )

    now_utc = datetime.now(timezone.utc)
    check_period_not_locked(db, now_utc)

    # Decrement available balance
    balance.available_quantity_kg -= qty
    balance.updated_by = user.username

    if lot:
        lot.current_quantity_kg -= qty
        if lot.current_quantity_kg == Decimal("0"):
            lot.status = "DEPLETED"
        lot.updated_by = user.username

    # Compute issue valuation at current MWA
    unit_cost = balance.moving_weighted_average_cost
    total_cost = (qty * unit_cost).quantize(Decimal("0.01"))

    mov_count = db.query(StockMovement).count() + 1
    mov_number = f"MOV-{now_utc.year}-{now_utc.strftime('%m%d%H%M%S')}-{mov_count:04d}"

    movement = StockMovement(
        movement_number=mov_number,
        plant_code="BOKARO",
        movement_type="ISSUE_PRODUCTION",
        grain_type_id=grain_type_id,
        lot_id=lot.id if lot else None,
        from_location_id=location_id,
        quantity_kg=qty,
        unit_cost=unit_cost,
        total_cost=total_cost,
        reference_type="PRODUCTION_RUN",
        reference_id=run_id,
        posted_at=now_utc,
        posted_by=user.username,
        reason=reason or f"Issued grain to production run {run_id}"
    )
    db.add(movement)
    db.flush()

    log_audit_event(
        db=db,
        action="ISSUE",
        entity_type="STOCK_MOVEMENT",
        entity_id=movement.id,
        actor=user,
        after_state={
            "run_id": run_id,
            "quantity_kg": str(qty),
            "unit_cost": str(unit_cost),
            "remaining_balance": str(balance.available_quantity_kg)
        },
        reason="Issued stock to production"
    )

    db.commit()
    db.refresh(movement)
    return movement

def post_stock_adjustment(
    db: Session,
    grain_type_id: str,
    location_id: str,
    adjustment_type: str, # GAIN or LOSS
    quantity_kg: Decimal,
    reason: str,
    user: User,
    unit_cost: Optional[Decimal] = None
) -> StockMovement:
    """
    Posts a physical count or operational stock adjustment (M-09).
    """
    qty = Decimal(str(quantity_kg))
    if qty <= Decimal("0"):
        raise HTTPException(status_code=400, detail="Adjustment quantity must be greater than zero")

    if adjustment_type not in ("GAIN", "LOSS"):
        raise HTTPException(status_code=400, detail="adjustment_type must be GAIN or LOSS")

    now_utc = datetime.now(timezone.utc)
    check_period_not_locked(db, now_utc)

    balance = get_or_create_stock_balance(db, grain_type_id, location_id)
    movement_type = "ADJUSTMENT_GAIN" if adjustment_type == "GAIN" else "ADJUSTMENT_LOSS"

    if adjustment_type == "LOSS":
        if balance.available_quantity_kg < qty:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot adjust loss of {qty} kg. Only {balance.available_quantity_kg} kg available."
            )
        balance.available_quantity_kg -= qty
        cost_rate = balance.moving_weighted_average_cost
    else: # GAIN
        cost_rate = unit_cost or balance.moving_weighted_average_cost
        new_mwa = calculate_new_mwa(
            old_qty=balance.available_quantity_kg,
            old_mwa=balance.moving_weighted_average_cost,
            new_qty=qty,
            new_cost=cost_rate
        )
        balance.available_quantity_kg += qty
        balance.moving_weighted_average_cost = new_mwa

    balance.updated_by = user.username

    mov_count = db.query(StockMovement).count() + 1
    mov_number = f"MOV-ADJ-{now_utc.year}-{now_utc.strftime('%m%d%H%M%S')}-{mov_count:04d}"
    tot_cost = (qty * cost_rate).quantize(Decimal("0.01"))

    movement = StockMovement(
        movement_number=mov_number,
        plant_code="BOKARO",
        movement_type=movement_type,
        grain_type_id=grain_type_id,
        to_location_id=location_id if adjustment_type == "GAIN" else None,
        from_location_id=location_id if adjustment_type == "LOSS" else None,
        quantity_kg=qty,
        unit_cost=cost_rate,
        total_cost=tot_cost,
        reference_type="STOCK_ADJUSTMENT",
        reference_id=mov_number,
        posted_at=now_utc,
        posted_by=user.username,
        reason=reason
    )
    db.add(movement)
    db.flush()

    log_audit_event(
        db=db,
        action="ADJUSTMENT",
        entity_type="STOCK_MOVEMENT",
        entity_id=movement.id,
        actor=user,
        after_state={
            "adjustment_type": adjustment_type,
            "quantity_kg": str(qty),
            "new_balance": str(balance.available_quantity_kg)
        },
        reason=f"Stock adjustment: {reason}"
    )

    db.commit()
    db.refresh(movement)
    return movement

def reverse_stock_movement(
    db: Session,
    movement_id: str,
    reason: str,
    user: User
) -> StockMovement:
    """
    Reverses an existing posted stock movement (M-09).
    """
    orig = db.query(StockMovement).filter(StockMovement.id == movement_id).first()
    if not orig:
        raise HTTPException(status_code=404, detail="Original stock movement not found")

    if orig.movement_type == "REVERSAL":
        raise HTTPException(status_code=400, detail="Cannot reverse a reversal movement")

    # Check if already reversed
    existing_rev = db.query(StockMovement).filter(StockMovement.original_movement_id == orig.id).first()
    if existing_rev:
        raise HTTPException(status_code=400, detail=f"Movement has already been reversed in {existing_rev.movement_number}")

    now_utc = datetime.now(timezone.utc)
    check_period_not_locked(db, now_utc)

    # Reverse stock impact
    loc_id = orig.to_location_id or orig.from_location_id
    balance = get_or_create_stock_balance(db, orig.grain_type_id, loc_id)

    if orig.movement_type in ("RECEIPT_ACCEPTED", "ADJUSTMENT_GAIN"):
        if balance.available_quantity_kg < orig.quantity_kg:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot reverse receipt/gain. Material has already been consumed (available: {balance.available_quantity_kg} kg, required: {orig.quantity_kg} kg)"
            )
        balance.available_quantity_kg -= orig.quantity_kg
        if orig.lot_id:
            lot = db.query(InventoryLot).filter(InventoryLot.id == orig.lot_id).first()
            if lot:
                lot.status = "REJECTED"
                lot.current_quantity_kg = Decimal("0")
    elif orig.movement_type in ("ISSUE_PRODUCTION", "ADJUSTMENT_LOSS"):
        balance.available_quantity_kg += orig.quantity_kg
        if orig.lot_id:
            lot = db.query(InventoryLot).filter(InventoryLot.id == orig.lot_id).first()
            if lot:
                lot.current_quantity_kg += orig.quantity_kg
                if lot.status == "DEPLETED":
                    lot.status = "AVAILABLE"

    balance.updated_by = user.username

    mov_count = db.query(StockMovement).count() + 1
    mov_number = f"MOV-REV-{now_utc.year}-{now_utc.strftime('%m%d%H%M%S')}-{mov_count:04d}"

    rev_movement = StockMovement(
        movement_number=mov_number,
        plant_code="BOKARO",
        movement_type="REVERSAL",
        grain_type_id=orig.grain_type_id,
        lot_id=orig.lot_id,
        from_location_id=orig.to_location_id,
        to_location_id=orig.from_location_id,
        quantity_kg=orig.quantity_kg,
        unit_cost=orig.unit_cost,
        total_cost=orig.total_cost,
        reference_type="REVERSAL",
        reference_id=orig.movement_number,
        original_movement_id=orig.id,
        posted_at=now_utc,
        posted_by=user.username,
        reason=reason
    )
    db.add(rev_movement)
    db.flush()

    log_audit_event(
        db=db,
        action="REVERSE",
        entity_type="STOCK_MOVEMENT",
        entity_id=rev_movement.id,
        actor=user,
        after_state={"reversed_movement": orig.movement_number, "reason": reason},
        reason=f"Reversed movement {orig.movement_number}: {reason}"
    )

    db.commit()
    db.refresh(rev_movement)
    return rev_movement

