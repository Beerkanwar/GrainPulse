from sqlalchemy import Column, String, Numeric, DateTime, Date, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin

class ProductionRun(Base, TimestampMixin):
    __tablename__ = "production_runs"

    run_number = Column(String(50), unique=True, nullable=False, index=True)
    plant_code = Column(String(50), default="BOKARO", nullable=False)
    production_date = Column(Date, nullable=False, index=True)
    shift_code = Column(String(10), nullable=False) # A, B, C
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)

    product_id = Column(String(36), ForeignKey("products.id"), nullable=False, index=True)
    process_area = Column(String(100), default="Distillery & Fermentation Unit", nullable=False)

    status = Column(String(30), default="DRAFT", nullable=False, index=True)
    # DRAFT -> SUBMITTED -> APPROVED -> COSTED; REOPEN_REQUESTED -> REOPENED
    supervisor_name = Column(String(100), nullable=False)
    approved_by = Column(String(100), nullable=True)
    approved_at = Column(DateTime, nullable=True)

    source_record_id = Column(String(100), nullable=True) # Shift logbook / SAP shift id
    downtime_hours = Column(Numeric(6, 2), default=0, nullable=False)
    downtime_reason = Column(String(255), nullable=True)
    remarks = Column(Text, nullable=True)

    product = relationship("Product")
    inputs = relationship("ProductionInput", back_populates="run", cascade="all, delete-orphan")
    outputs = relationship("ProductionOutput", back_populates="run", cascade="all, delete-orphan")
    ddgs_records = relationship("DdgsRecord", back_populates="run", cascade="all, delete-orphan")
    utility_readings = relationship("UtilityReading", back_populates="run")
    cost_calculation = relationship("CostCalculation", back_populates="run", uselist=False)

class ProductionInput(Base, TimestampMixin):
    __tablename__ = "production_inputs"

    run_id = Column(String(36), ForeignKey("production_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    input_type = Column(String(30), nullable=False) # GRAIN, ENZYME, YEAST, NUTRIENT, CHEMICAL, ANTIFOAM, OTHER

    grain_type_id = Column(String(36), ForeignKey("grain_types.id"), nullable=True, index=True)
    item_id = Column(String(36), ForeignKey("input_items.id"), nullable=True, index=True)
    lot_id = Column(String(36), ForeignKey("inventory_lots.id"), nullable=True, index=True)

    quantity = Column(Numeric(18, 4), nullable=False)
    uom = Column(String(20), default="KG", nullable=False)
    unit_cost = Column(Numeric(18, 4), default=0, nullable=False)
    total_cost = Column(Numeric(18, 2), default=0, nullable=False)

    source_movement_id = Column(String(36), ForeignKey("stock_movements.id"), nullable=True)
    is_unallocated_lot = Column(Boolean, default=False, nullable=False)

    run = relationship("ProductionRun", back_populates="inputs")
    grain_type = relationship("GrainType")
    item = relationship("InputItem")
    lot = relationship("InventoryLot")

class ProductionOutput(Base, TimestampMixin):
    __tablename__ = "production_outputs"

    run_id = Column(String(36), ForeignKey("production_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(String(36), ForeignKey("products.id"), nullable=False, index=True)

    observed_volume_l = Column(Numeric(18, 4), nullable=True)
    temperature_c = Column(Numeric(6, 2), default=20.0, nullable=False)
    density = Column(Numeric(8, 4), nullable=True)
    abv_percent = Column(Numeric(6, 2), nullable=True) # e.g. 99.60

    standard_volume_l = Column(Numeric(18, 4), nullable=False)
    saleable_standard_volume_l = Column(Numeric(18, 4), nullable=False)
    rejected_standard_volume_l = Column(Numeric(18, 4), default=0, nullable=False)

    # Computed in service layer
    saleable_kl = Column(Numeric(18, 4), nullable=False) # saleable_standard_volume_l / 1000
    saleable_klaa = Column(Numeric(18, 4), nullable=True) # saleable_kl * (abv / 100)

    sample_id = Column(String(36), ForeignKey("quality_samples.id"), nullable=True)
    qc_status = Column(String(30), default="ACCEPTED", nullable=False)

    run = relationship("ProductionRun", back_populates="outputs")
    product = relationship("Product")

class DdgsRecord(Base, TimestampMixin):
    __tablename__ = "ddgs_records"

    run_id = Column(String(36), ForeignKey("production_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity_kg = Column(Numeric(18, 4), nullable=False)
    moisture_pct = Column(Numeric(6, 2), default=10.0, nullable=False)
    storage_location_id = Column(String(36), ForeignKey("storage_locations.id"), nullable=True)
    saleable_stock_kg = Column(Numeric(18, 4), default=0, nullable=False)
    remarks = Column(String(255), nullable=True)

    run = relationship("ProductionRun", back_populates="ddgs_records")

