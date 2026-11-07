from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey, Text, Boolean, CheckConstraint
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin

class InventoryLot(Base, TimestampMixin):
    __tablename__ = "inventory_lots"
    __table_args__ = (
        CheckConstraint('current_quantity_kg >= 0', name='check_lot_current_quantity_non_negative'),
    )

    lot_code = Column(String(50), unique=True, nullable=False, index=True)
    plant_code = Column(String(50), default="BOKARO", nullable=False)
    grain_type_id = Column(String(36), ForeignKey("grain_types.id"), nullable=False, index=True)
    receipt_id = Column(String(36), ForeignKey("goods_receipts.id"), nullable=True, index=True)
    location_id = Column(String(36), ForeignKey("storage_locations.id"), nullable=True, index=True)

    initial_quantity_kg = Column(Numeric(18, 4), nullable=False)
    current_quantity_kg = Column(Numeric(18, 4), nullable=False)
    landed_cost_per_kg = Column(Numeric(18, 4), nullable=False)

    status = Column(String(30), default="AVAILABLE", nullable=False, index=True)
    # QUARANTINE, AVAILABLE, DEPLETED, REJECTED

    receipt = relationship("GoodsReceipt", back_populates="lots")
    movements = relationship("StockMovement", back_populates="lot")

class StockMovement(Base, TimestampMixin):
    __tablename__ = "stock_movements"

    movement_number = Column(String(50), unique=True, nullable=False, index=True)
    plant_code = Column(String(50), default="BOKARO", nullable=False)
    movement_type = Column(String(50), nullable=False, index=True)
    # RECEIPT_ACCEPTED, QUARANTINE, ISSUE_PRODUCTION, RETURN_PRODUCTION, TRANSFER, ADJUSTMENT_GAIN, ADJUSTMENT_LOSS, REVERSAL

    grain_type_id = Column(String(36), ForeignKey("grain_types.id"), nullable=False, index=True)
    lot_id = Column(String(36), ForeignKey("inventory_lots.id"), nullable=True, index=True)
    from_location_id = Column(String(36), ForeignKey("storage_locations.id"), nullable=True, index=True)
    to_location_id = Column(String(36), ForeignKey("storage_locations.id"), nullable=True, index=True)

    quantity_kg = Column(Numeric(18, 4), nullable=False)
    unit_cost = Column(Numeric(18, 4), default=0, nullable=False)
    total_cost = Column(Numeric(18, 2), default=0, nullable=False)

    reference_type = Column(String(50), nullable=True) # GOODS_RECEIPT, PRODUCTION_RUN, PHYSICAL_COUNT, REVERSAL
    reference_id = Column(String(50), nullable=True, index=True)
    original_movement_id = Column(String(36), ForeignKey("stock_movements.id"), nullable=True)

    posted_at = Column(DateTime, nullable=False)
    posted_by = Column(String(100), nullable=False)
    reason = Column(String(255), nullable=True)
    remarks = Column(Text, nullable=True)

    lot = relationship("InventoryLot", back_populates="movements")

class StockBalance(Base, TimestampMixin):
    __tablename__ = "stock_balances"
    __table_args__ = (
        CheckConstraint('available_quantity_kg >= 0', name='check_available_quantity_non_negative'),
    )

    plant_code = Column(String(50), default="BOKARO", nullable=False)
    grain_type_id = Column(String(36), ForeignKey("grain_types.id"), nullable=False, index=True)
    location_id = Column(String(36), ForeignKey("storage_locations.id"), nullable=False, index=True)

    available_quantity_kg = Column(Numeric(18, 4), default=0, nullable=False)
    quarantine_quantity_kg = Column(Numeric(18, 4), default=0, nullable=False)
    rejected_quantity_kg = Column(Numeric(18, 4), default=0, nullable=False)

    moving_weighted_average_cost = Column(Numeric(18, 4), default=0, nullable=False)
    last_reconciled_at = Column(DateTime, nullable=True)

