import re
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session
from typing import List, Optional
from decimal import Decimal
from datetime import datetime, timezone
from app.db.session import get_db
from app.db.models.masters import (
    Supplier, GrainType, Product, StorageLocation, InputItem, InputRate
)
from app.db.models.user import User
from app.core.auth import get_current_user, require_permission
from app.core.rbac import PermissionEnum
from app.modules.audit.service import log_audit_event

router = APIRouter(prefix="/masters", tags=["Master Data"])

GSTIN_REGEX = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")

# Schemas
class SupplierCreate(BaseModel):
    code: str
    name: str
    category: str = "GRAIN_SUPPLIER"
    gstin: Optional[str] = None
    sap_vendor_code: Optional[str] = None
    contact_person: Optional[str] = None
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    address: Optional[str] = None
    state: Optional[str] = "Jharkhand"
    payment_terms: Optional[str] = None
    active: bool = True

    @field_validator("gstin")
    @classmethod
    def validate_gstin(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        cleaned = v.strip().upper()
        if not GSTIN_REGEX.match(cleaned):
            raise ValueError(
                f"Invalid Indian GSTIN format: '{v}'. Expected 15 characters, e.g. 20AAACB1234F1Z5."
            )
        return cleaned

class SupplierResponse(SupplierCreate):
    id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class GrainTypeResponse(BaseModel):
    id: str
    code: str
    name: str
    default_uom: str
    standard_moisture_pct: Decimal
    standard_starch_pct: Optional[Decimal] = None
    active: bool

    class Config:
        from_attributes = True

class ProductResponse(BaseModel):
    id: str
    code: str
    name: str
    product_family: str
    uom: str
    standard_abv_pct: Decimal
    costing_enabled: bool
    active: bool

    class Config:
        from_attributes = True

class StorageLocationResponse(BaseModel):
    id: str
    code: str
    name: str
    location_type: str
    capacity_mt: Optional[Decimal] = None
    active: bool

    class Config:
        from_attributes = True

class InputItemResponse(BaseModel):
    id: str
    code: str
    name: str
    category: str
    uom: str
    active: bool
    current_rate: Optional[Decimal] = None

    class Config:
        from_attributes = True

# Endpoints
@router.get("/suppliers", response_model=List[SupplierResponse])
def get_suppliers(
    active_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.MASTERS_VIEW))
):
    query = db.query(Supplier)
    if active_only:
        query = query.filter(Supplier.active == True)
    return query.order_by(Supplier.name).all()

@router.post("/suppliers", response_model=SupplierResponse)
def create_supplier(
    supplier_data: SupplierCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.MASTERS_EDIT))
):
    existing = db.query(Supplier).filter(Supplier.code == supplier_data.code.strip().upper()).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Supplier with code '{supplier_data.code}' already exists")

    if supplier_data.sap_vendor_code and supplier_data.sap_vendor_code.strip():
        existing_sap = db.query(Supplier).filter(
            Supplier.sap_vendor_code == supplier_data.sap_vendor_code.strip()
        ).first()
        if existing_sap:
            raise HTTPException(
                status_code=400,
                detail=f"Supplier with SAP vendor code '{supplier_data.sap_vendor_code}' already exists"
            )

    supplier = Supplier(
        code=supplier_data.code.strip().upper(),
        name=supplier_data.name.strip(),
        category=supplier_data.category,
        gstin=supplier_data.gstin.strip().upper() if supplier_data.gstin else None,
        sap_vendor_code=supplier_data.sap_vendor_code.strip() if supplier_data.sap_vendor_code else None,
        contact_person=supplier_data.contact_person,
        contact_phone=supplier_data.contact_phone,
        contact_email=supplier_data.contact_email,
        address=supplier_data.address,
        state=supplier_data.state,
        payment_terms=supplier_data.payment_terms,
        active=supplier_data.active,
        plant_code="BOKARO",
        created_by=current_user.username,
        updated_by=current_user.username
    )
    db.add(supplier)
    db.flush()

    log_audit_event(
        db=db,
        action="CREATE",
        entity_type="SUPPLIER",
        entity_id=supplier.id,
        actor=current_user,
        after_state={"code": supplier.code, "name": supplier.name, "gstin": supplier.gstin, "sap_vendor_code": supplier.sap_vendor_code},
        reason="Created new supplier master"
    )
    db.commit()
    db.refresh(supplier)
    return supplier

@router.put("/suppliers/{supplier_id}", response_model=SupplierResponse)
def update_supplier(
    supplier_id: str,
    supplier_data: SupplierCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.MASTERS_EDIT))
):
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")

    if supplier_data.sap_vendor_code and supplier_data.sap_vendor_code.strip():
        existing_sap = db.query(Supplier).filter(
            Supplier.sap_vendor_code == supplier_data.sap_vendor_code.strip(),
            Supplier.id != supplier_id
        ).first()
        if existing_sap:
            raise HTTPException(
                status_code=400,
                detail=f"Supplier with SAP vendor code '{supplier_data.sap_vendor_code}' already exists"
            )

    before_state = {"name": supplier.name, "gstin": supplier.gstin, "sap_vendor_code": supplier.sap_vendor_code, "active": supplier.active}

    supplier.name = supplier_data.name.strip()
    supplier.category = supplier_data.category
    supplier.gstin = supplier_data.gstin.strip().upper() if supplier_data.gstin else None
    supplier.sap_vendor_code = supplier_data.sap_vendor_code.strip() if supplier_data.sap_vendor_code else None
    supplier.contact_person = supplier_data.contact_person
    supplier.contact_phone = supplier_data.contact_phone
    supplier.contact_email = supplier_data.contact_email
    supplier.address = supplier_data.address
    supplier.state = supplier_data.state
    supplier.payment_terms = supplier_data.payment_terms
    supplier.active = supplier_data.active
    supplier.updated_by = current_user.username

    log_audit_event(
        db=db,
        action="UPDATE",
        entity_type="SUPPLIER",
        entity_id=supplier.id,
        actor=current_user,
        before_state=before_state,
        after_state={"name": supplier.name, "gstin": supplier.gstin, "sap_vendor_code": supplier.sap_vendor_code, "active": supplier.active},
        reason="Updated supplier master details"
    )
    db.commit()
    db.refresh(supplier)
    return supplier

@router.get("/grain-types", response_model=List[GrainTypeResponse])
def get_grain_types(
    active_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.MASTERS_VIEW))
):
    query = db.query(GrainType)
    if active_only:
        query = query.filter(GrainType.active == True)
    return query.order_by(GrainType.code).all()

@router.get("/products", response_model=List[ProductResponse])
def get_products(
    active_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.MASTERS_VIEW))
):
    query = db.query(Product)
    if active_only:
        query = query.filter(Product.active == True)
    return query.order_by(Product.code).all()

@router.get("/storage-locations", response_model=List[StorageLocationResponse])
def get_storage_locations(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.MASTERS_VIEW))
):
    return db.query(StorageLocation).filter(StorageLocation.active == True).order_by(StorageLocation.code).all()

@router.get("/input-items", response_model=List[InputItemResponse])
def get_input_items(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.MASTERS_VIEW))
):
    items = db.query(InputItem).filter(InputItem.active == True).order_by(InputItem.category, InputItem.name).all()
    results = []
    now_utc = datetime.now(timezone.utc)
    for item in items:
        # Get active rate
        rate_obj = db.query(InputRate).filter(
            InputRate.item_id == item.id,
            InputRate.effective_from <= now_utc,
            (InputRate.effective_to == None) | (InputRate.effective_to >= now_utc)
        ).order_by(InputRate.effective_from.desc()).first()

        results.append(InputItemResponse(
            id=item.id,
            code=item.code,
            name=item.name,
            category=item.category,
            uom=item.uom,
            active=item.active,
            current_rate=rate_obj.rate if rate_obj else None
        ))
    return results

