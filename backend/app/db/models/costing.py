from sqlalchemy import Column, String, Numeric, DateTime, Date, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin

class CostPolicyVersion(Base, TimestampMixin):
    __tablename__ = "cost_policy_versions"

    plant_code = Column(String(50), default="BOKARO", nullable=False)
    version_number = Column(String(50), unique=True, nullable=False, index=True)
    effective_from = Column(DateTime, nullable=False)
    effective_to = Column(DateTime, nullable=True)

    include_freight = Column(Boolean, default=True, nullable=False)
    include_unloading = Column(Boolean, default=True, nullable=False)
    include_recoverable_gst = Column(Boolean, default=False, nullable=False) # Excluded by default per financial mandate
    byproduct_credit_mode = Column(String(50), default="SEPARATE_CONTRIBUTION", nullable=False)
    mwa_valuation_enabled = Column(Boolean, default=True, nullable=False)

    is_active = Column(Boolean, default=True, nullable=False)
    approved_by = Column(String(100), nullable=True) # CFO / Finance Controller
    approved_at = Column(DateTime, nullable=True)
    description = Column(String(255), nullable=True)

class CostCalculation(Base, TimestampMixin):
    __tablename__ = "cost_calculations"

    plant_code = Column(String(50), default="BOKARO", nullable=False)
    production_run_id = Column(String(36), ForeignKey("production_runs.id"), nullable=False, unique=True, index=True)
    calculation_date = Column(Date, nullable=False, index=True)
    formula_version = Column(String(50), default="GP-FORMULA-v1.0", nullable=False)
    policy_version_id = Column(String(36), ForeignKey("cost_policy_versions.id"), nullable=True)

    # Direct Material Costs (INR)
    grain_cost = Column(Numeric(18, 2), default=0.00, nullable=False)
    chemicals_cost = Column(Numeric(18, 2), default=0.00, nullable=False)
    enzymes_cost = Column(Numeric(18, 2), default=0.00, nullable=False)
    other_consumables_cost = Column(Numeric(18, 2), default=0.00, nullable=False)
    direct_material_cost = Column(Numeric(18, 2), default=0.00, nullable=False)

    # Utility Costs (INR)
    steam_cost = Column(Numeric(18, 2), default=0.00, nullable=False)
    electricity_cost = Column(Numeric(18, 2), default=0.00, nullable=False)
    water_cost = Column(Numeric(18, 2), default=0.00, nullable=False)
    boiler_fuel_cost = Column(Numeric(18, 2), default=0.00, nullable=False)
    utility_cost = Column(Numeric(18, 2), default=0.00, nullable=False)

    # Total Variable Manufacturing Cost
    variable_manufacturing_cost = Column(Numeric(18, 2), default=0.00, nullable=False)

    # Production Output Basis
    saleable_kl = Column(Numeric(18, 4), nullable=False)
    saleable_klaa = Column(Numeric(18, 4), nullable=True)

    # Unit Costs (INR / Unit)
    cost_per_kl = Column(Numeric(18, 2), nullable=True) # variable_manufacturing_cost / saleable_kl
    cost_per_klaa = Column(Numeric(18, 2), nullable=True) # variable_manufacturing_cost / saleable_klaa

    # Intensities
    grain_kg_per_kl = Column(Numeric(18, 4), nullable=True)
    grain_kg_per_klaa = Column(Numeric(18, 4), nullable=True)
    steam_kg_per_kl = Column(Numeric(18, 4), nullable=True)
    power_kwh_per_kl = Column(Numeric(18, 4), nullable=True)
    water_m3_per_kl = Column(Numeric(18, 4), nullable=True)

    # Completeness & Audit
    completeness_status = Column(String(30), default="COMPLETE", nullable=False, index=True)
    # COMPLETE, PROVISIONAL, INCOMPLETE, LOCKED
    missing_inputs_reason = Column(Text, nullable=True)
    calculated_at = Column(DateTime, nullable=False)

    run = relationship("ProductionRun", back_populates="cost_calculation")
    policy = relationship("CostPolicyVersion")

class PeriodLock(Base, TimestampMixin):
    __tablename__ = "period_locks"

    plant_code = Column(String(50), default="BOKARO", nullable=False)
    period_start = Column(Date, nullable=False, index=True)
    period_end = Column(Date, nullable=False, index=True)
    period_name = Column(String(100), nullable=False)

    status = Column(String(30), default="LOCKED", nullable=False, index=True) # OPEN, LOCKED, REOPENED
    locked_by = Column(String(100), nullable=False)
    locked_at = Column(DateTime, nullable=False)
    reopened_by = Column(String(100), nullable=True)
    reopened_at = Column(DateTime, nullable=True)
    reopen_reason = Column(Text, nullable=True)

