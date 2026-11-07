from sqlalchemy import Column, String, Numeric, DateTime, Date, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin

class UtilityMeter(Base, TimestampMixin):
    __tablename__ = "utility_meters"

    meter_code = Column(String(50), unique=True, nullable=False, index=True)
    plant_code = Column(String(50), default="BOKARO", nullable=False)
    meter_name = Column(String(100), nullable=False)
    utility_type = Column(String(50), nullable=False, index=True)
    # STEAM, ELECTRICITY_GRID, ELECTRICITY_CAPTIVE, ELECTRICITY_EXPORT, WATER, BOILER_FUEL
    uom = Column(String(20), nullable=False) # KG, MT, KWH, MWH, M3
    location = Column(String(100), nullable=True)
    rollover_limit = Column(Numeric(18, 4), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    readings = relationship("UtilityReading", back_populates="meter")

class UtilityReading(Base, TimestampMixin):
    __tablename__ = "utility_readings"

    plant_code = Column(String(50), default="BOKARO", nullable=False)
    meter_id = Column(String(36), ForeignKey("utility_meters.id"), nullable=False, index=True)
    production_run_id = Column(String(36), ForeignKey("production_runs.id"), nullable=True, index=True)

    reading_date = Column(Date, nullable=False, index=True)
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)

    start_reading = Column(Numeric(18, 4), nullable=True)
    end_reading = Column(Numeric(18, 4), nullable=True)
    quantity = Column(Numeric(18, 4), nullable=False)
    uom = Column(String(20), nullable=False)

    tariff_rate = Column(Numeric(18, 4), default=0, nullable=False)
    total_cost = Column(Numeric(18, 2), default=0, nullable=False)

    allocation_method = Column(String(50), default="DIRECT_METER", nullable=False) # DIRECT_METER, SHIFT_PRO_RATA, PLANT_ALLOCATED
    source_type = Column(String(30), default="MANUAL", nullable=False) # MANUAL, SCADA_LOG, CSV_IMPORT
    status = Column(String(30), default="APPROVED", nullable=False)
    approved_by = Column(String(100), nullable=True)
    remarks = Column(Text, nullable=True)

    meter = relationship("UtilityMeter", back_populates="readings")
    run = relationship("ProductionRun", back_populates="utility_readings")

class UtilityTariff(Base, TimestampMixin):
    __tablename__ = "utility_tariffs"

    plant_code = Column(String(50), default="BOKARO", nullable=False)
    utility_type = Column(String(50), nullable=False, index=True)
    rate = Column(Numeric(18, 4), nullable=False)
    currency = Column(String(10), default="INR", nullable=False)
    uom = Column(String(20), nullable=False)
    effective_from = Column(DateTime, nullable=False)
    effective_to = Column(DateTime, nullable=True)
    approved_by = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    source_document = Column(String(100), nullable=True)

