from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import List, Optional
from decimal import Decimal
from datetime import datetime, timezone
import uuid

from app.db.session import get_db
from app.db.models.procurement import GoodsReceipt, ReceiptCharge
from app.db.models.masters import Supplier, GrainType, StorageLocation
from app.db.models.quality import QualitySample, QualitySpecification
from app.db.models.user import User
from app.core.auth import get_current_user, require_permission
from app.core.rbac import PermissionEnum
from app.modules.procurement.service import (
    calculate_net_weight, calculate_landed_amount, calculate_landed_cost_per_kg
)
from app.modules.audit.service import log_audit_event
from app.core.governance import check_period_not_locked

router = APIRouter(prefix="/receipts", tags=["Goods Receipts & Weighbridge"])

class GoodsReceiptCreate(BaseModel):
    supplier_id: str
    grain_type_id: str
    storage_location_id: Optional[str] = None
    po_reference: Optional[str] = None
    vehicle_number: str
    transporter: Optional[str] = None
    weighbridge_ticket: str
    gross_weight_kg: Decimal
    tare_weight_kg: Decimal
    receipt_date: Optional[datetime] = None
    invoice_number: Optional[str] = None
    invoice_date: Optional[datetime] = None
    invoice_base_amount: Decimal = Decimal("0.00")
    freight_amount: Decimal = Decimal("0.00")
    unloading_amount: Decimal = Decimal("0.00")
    non_recoverable_tax_amount: Decimal = Decimal("0.00")
    recoverable_gst_amount: Decimal = Decimal("0.00")
    discount_amount: Decimal = Decimal("0.00")
    remarks: Optional[str] = None

class GoodsReceiptResponse(BaseModel):
    id: str
    grn_number: str
    plant_code: str
    supplier_id: str
    supplier_name: Optional[str] = None
    grain_type_id: str
    grain_type_name: Optional[str] = None
    storage_location_id: Optional[str] = None
    storage_location_name: Optional[str] = None
    po_reference: Optional[str] = None
    vehicle_number: str
    transporter: Optional[str] = None
    weighbridge_ticket: str
    gross_weight_kg: Decimal
    tare_weight_kg: Decimal
    net_weight_kg: Decimal
    accepted_weight_kg: Decimal
    rejected_weight_kg: Decimal
    receipt_date: datetime
    status: str
    invoice_number: Optional[str] = None
    invoice_date: Optional[datetime] = None
    invoice_base_amount: Decimal
    freight_amount: Decimal
    unloading_amount: Decimal
    non_recoverable_tax_amount: Decimal
    recoverable_gst_amount: Decimal
    discount_amount: Decimal
    eligible_landed_amount: Decimal
    landed_cost_per_kg: Decimal
    source_type: str
    remarks: Optional[str] = None
    posted_at: Optional[datetime] = None
    posted_by: Optional[str] = None
    sample_id: Optional[str] = None
    sample_status: Optional[str] = None

    class Config:
        from_attributes = True

def _build_receipt_response(r: GoodsReceipt) -> GoodsReceiptResponse:
    sample = r.quality_samples[0] if r.quality_samples else None
    return GoodsReceiptResponse(
        id=r.id,
        grn_number=r.grn_number,
        plant_code=r.plant_code,
        supplier_id=r.supplier_id,
        supplier_name=r.supplier.name if r.supplier else None,
        grain_type_id=r.grain_type_id,
        grain_type_name=r.grain_type.name if r.grain_type else None,
        storage_location_id=r.storage_location_id,
        storage_location_name=None,
        po_reference=r.po_reference,
        vehicle_number=r.vehicle_number,
        transporter=r.transporter,
        weighbridge_ticket=r.weighbridge_ticket,
        gross_weight_kg=r.gross_weight_kg,
        tare_weight_kg=r.tare_weight_kg,
        net_weight_kg=r.net_weight_kg,
        accepted_weight_kg=r.accepted_weight_kg,
        rejected_weight_kg=r.rejected_weight_kg,
        receipt_date=r.receipt_date,
        status=r.status,
        invoice_number=r.invoice_number,
        invoice_date=r.invoice_date,
        invoice_base_amount=r.invoice_base_amount,
        freight_amount=r.freight_amount,
        unloading_amount=r.unloading_amount,
        non_recoverable_tax_amount=r.non_recoverable_tax_amount,
        recoverable_gst_amount=r.recoverable_gst_amount,
        discount_amount=r.discount_amount,
        eligible_landed_amount=r.eligible_landed_amount,
        landed_cost_per_kg=r.landed_cost_per_kg,
        source_type=r.source_type,
        remarks=r.remarks,
        posted_at=r.posted_at,
        posted_by=r.posted_by,
        sample_id=sample.id if sample else None,
        sample_status=sample.status if sample else None
    )

@router.get("", response_model=List[GoodsReceiptResponse])
def get_receipts(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    status_filter: Optional[str] = None,
    supplier_id: Optional[str] = None,
    grain_type_id: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = db.query(GoodsReceipt)

    if start_date:
        query = query.filter(GoodsReceipt.receipt_date >= start_date)
    if end_date:
        query = query.filter(GoodsReceipt.receipt_date <= end_date)
    if status_filter:
        query = query.filter(GoodsReceipt.status == status_filter)
    if supplier_id:
        query = query.filter(GoodsReceipt.supplier_id == supplier_id)
    if grain_type_id:
        query = query.filter(GoodsReceipt.grain_type_id == grain_type_id)
    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            (GoodsReceipt.grn_number.ilike(search_pattern)) |
            (GoodsReceipt.vehicle_number.ilike(search_pattern)) |
            (GoodsReceipt.weighbridge_ticket.ilike(search_pattern)) |
            (GoodsReceipt.invoice_number.ilike(search_pattern))
        )

    receipts = query.order_by(GoodsReceipt.receipt_date.desc()).offset(offset).limit(limit).all()
    return [_build_receipt_response(r) for r in receipts]

@router.get("/{receipt_id}", response_model=GoodsReceiptResponse)
def get_receipt_by_id(
    receipt_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    receipt = db.query(GoodsReceipt).filter(GoodsReceipt.id == receipt_id).first()
    if not receipt:
        raise HTTPException(status_code=404, detail="Goods receipt not found")
    return _build_receipt_response(receipt)

@router.post("", response_model=GoodsReceiptResponse)
def create_receipt(
    payload: GoodsReceiptCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.RECEIPTS_CREATE))
):
    # Business Governance: Enforce period locking
    check_period_not_locked(db, payload.receipt_date or datetime.now(timezone.utc))

    # Calculate net weight in backend
    net_weight = calculate_net_weight(payload.gross_weight_kg, payload.tare_weight_kg)

    # Calculate eligible landed cost (recoverable GST excluded)
    eligible_landed = calculate_landed_amount(
        invoice_base_amount=payload.invoice_base_amount,
        freight_amount=payload.freight_amount,
        unloading_amount=payload.unloading_amount,
        non_recoverable_tax_amount=payload.non_recoverable_tax_amount,
        discount_amount=payload.discount_amount
    )

    # Generate GRN sequence
    year = datetime.now(timezone.utc).year
    count = db.query(GoodsReceipt).count() + 1
    grn_number = f"GRN-{year}-{count:05d}"

    receipt = GoodsReceipt(
        grn_number=grn_number,
        plant_code="BOKARO",
        supplier_id=payload.supplier_id,
        grain_type_id=payload.grain_type_id,
        storage_location_id=payload.storage_location_id,
        po_reference=payload.po_reference,
        vehicle_number=payload.vehicle_number.strip().upper(),
        transporter=payload.transporter,
        weighbridge_ticket=payload.weighbridge_ticket.strip().upper(),
        gross_weight_kg=payload.gross_weight_kg,
        tare_weight_kg=payload.tare_weight_kg,
        net_weight_kg=net_weight,
        accepted_weight_kg=Decimal("0.0000"),
        rejected_weight_kg=Decimal("0.0000"),
        receipt_date=payload.receipt_date or datetime.now(timezone.utc),
        status="DRAFT",
        invoice_number=payload.invoice_number,
        invoice_date=payload.invoice_date,
        invoice_base_amount=payload.invoice_base_amount,
        freight_amount=payload.freight_amount,
        unloading_amount=payload.unloading_amount,
        non_recoverable_tax_amount=payload.non_recoverable_tax_amount,
        recoverable_gst_amount=payload.recoverable_gst_amount,
        discount_amount=payload.discount_amount,
        eligible_landed_amount=eligible_landed,
        landed_cost_per_kg=Decimal("0.0000"),
        source_type="MANUAL",
        remarks=payload.remarks,
        created_by=current_user.username,
        updated_by=current_user.username
    )
    db.add(receipt)
    db.flush()

    log_audit_event(
        db=db,
        action="CREATE",
        entity_type="GOODS_RECEIPT",
        entity_id=receipt.id,
        actor=current_user,
        after_state={"grn_number": receipt.grn_number, "net_weight_kg": str(receipt.net_weight_kg)},
        reason="Created draft goods receipt note"
    )
    db.commit()
    db.refresh(receipt)
    return _build_receipt_response(receipt)

@router.post("/{receipt_id}/submit", response_model=GoodsReceiptResponse)
def submit_receipt_for_qc(
    receipt_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.RECEIPTS_SUBMIT))
):
    receipt = db.query(GoodsReceipt).filter(GoodsReceipt.id == receipt_id).first()
    if not receipt:
        raise HTTPException(status_code=404, detail="Goods receipt not found")
    if receipt.status != "DRAFT":
        raise HTTPException(status_code=400, detail=f"Cannot submit receipt in status '{receipt.status}'. Must be DRAFT.")

    # Business Governance: Enforce period locking
    check_period_not_locked(db, receipt.receipt_date)

    # Create Quality Sample if not exists
    sample = db.query(QualitySample).filter(QualitySample.receipt_id == receipt.id).first()
    if not sample:
        # Get active spec for grain
        spec = db.query(QualitySpecification).filter(
            QualitySpecification.grain_type_id == receipt.grain_type_id,
            QualitySpecification.is_active == True
        ).first()

        count = db.query(QualitySample).count() + 1
        year = datetime.now(timezone.utc).year
        sample_number = f"QC-SAMP-{year}-{count:05d}"

        sample = QualitySample(
            sample_number=sample_number,
            plant_code="BOKARO",
            sample_type="GRAIN_RECEIPT",
            receipt_id=receipt.id,
            sample_date=datetime.now(timezone.utc),
            spec_version_id=spec.id if spec else None,
            status="PENDING",
            created_by=current_user.username
        )
        db.add(sample)

    receipt.status = "QC_PENDING"
    receipt.updated_by = current_user.username

    log_audit_event(
        db=db,
        action="SUBMIT",
        entity_type="GOODS_RECEIPT",
        entity_id=receipt.id,
        actor=current_user,
        before_state={"status": "DRAFT"},
        after_state={"status": "QC_PENDING"},
        reason="Submitted goods receipt for quality inspection"
    )
    db.commit()
    db.refresh(receipt)
    return _build_receipt_response(receipt)

