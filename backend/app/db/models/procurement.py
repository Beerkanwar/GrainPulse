from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin

class GoodsReceipt(Base, TimestampMixin):
    __tablename__ = "goods_receipts"

    grn_number = Column(String(50), unique=True, nullable=False, index=True)
    plant_code = Column(String(50), default="BOKARO", nullable=False)
    supplier_id = Column(String(36), ForeignKey("suppliers.id"), nullable=False, index=True)
    grain_type_id = Column(String(36), ForeignKey("grain_types.id"), nullable=False, index=True)
    storage_location_id = Column(String(36), ForeignKey("storage_locations.id"), nullable=True)

    po_reference = Column(String(100), nullable=True, index=True)
    vehicle_number = Column(String(50), nullable=False, index=True)
    transporter = Column(String(150), nullable=True)
    weighbridge_ticket = Column(String(100), nullable=False, index=True)

    # Weights
    gross_weight_kg = Column(Numeric(18, 4), nullable=False)
    tare_weight_kg = Column(Numeric(18, 4), nullable=False)
    net_weight_kg = Column(Numeric(18, 4), nullable=False) # Computed backend: gross - tare
    accepted_weight_kg = Column(Numeric(18, 4), default=0, nullable=False)
    rejected_weight_kg = Column(Numeric(18, 4), default=0, nullable=False)

    receipt_date = Column(DateTime, nullable=False, index=True)
    status = Column(String(30), default="DRAFT", nullable=False, index=True)
    # DRAFT -> SUBMITTED -> QC_PENDING -> ACCEPTED / ACCEPTED_WITH_DEVIATION / REJECTED -> POSTED -> REVERSED

    # Commercials
    invoice_number = Column(String(100), nullable=True, index=True)
    invoice_date = Column(DateTime, nullable=True)
    invoice_base_amount = Column(Numeric(18, 2), default=0.00, nullable=False)
    freight_amount = Column(Numeric(18, 2), default=0.00, nullable=False)
    unloading_amount = Column(Numeric(18, 2), default=0.00, nullable=False)
    non_recoverable_tax_amount = Column(Numeric(18, 2), default=0.00, nullable=False)
    recoverable_gst_amount = Column(Numeric(18, 2), default=0.00, nullable=False) # Excluded from landed cost by default
    discount_amount = Column(Numeric(18, 2), default=0.00, nullable=False)

    # Calculated Landed Values
    eligible_landed_amount = Column(Numeric(18, 2), default=0.00, nullable=False)
    landed_cost_per_kg = Column(Numeric(18, 4), default=0.0000, nullable=False)

    source_type = Column(String(30), default="MANUAL", nullable=False) # MANUAL, CSV_IMPORT, SAP_ADAPTER
    source_record_id = Column(String(100), nullable=True)
    remarks = Column(Text, nullable=True)

    # Posting info
    posted_at = Column(DateTime, nullable=True)
    posted_by = Column(String(100), nullable=True)
    reversal_reason = Column(Text, nullable=True)
    reversed_at = Column(DateTime, nullable=True)
    reversed_by = Column(String(100), nullable=True)

    supplier = relationship("Supplier", back_populates="receipts")
    grain_type = relationship("GrainType", back_populates="receipts")
    charges = relationship("ReceiptCharge", back_populates="receipt", cascade="all, delete-orphan")
    quality_samples = relationship("QualitySample", back_populates="receipt")
    lots = relationship("InventoryLot", back_populates="receipt")

class ReceiptCharge(Base, TimestampMixin):
    __tablename__ = "receipt_charges"

    receipt_id = Column(String(36), ForeignKey("goods_receipts.id", ondelete="CASCADE"), nullable=False, index=True)
    charge_type = Column(String(50), nullable=False) # FREIGHT, UNLOADING, TOLL, WEIGHMENT, TAX, OTHER
    amount = Column(Numeric(18, 2), nullable=False)
    is_recoverable = Column(Boolean, default=False, nullable=False)
    tax_code = Column(String(50), nullable=True)
    remarks = Column(String(255), nullable=True)

    receipt = relationship("GoodsReceipt", back_populates="charges")

