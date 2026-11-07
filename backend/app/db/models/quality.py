from sqlalchemy import Column, String, Boolean, Numeric, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin

class QualitySpecification(Base, TimestampMixin):
    __tablename__ = "quality_specifications"

    plant_code = Column(String(50), default="BOKARO", nullable=False)
    grain_type_id = Column(String(36), ForeignKey("grain_types.id"), nullable=True, index=True)
    product_id = Column(String(36), ForeignKey("products.id"), nullable=True, index=True)
    version = Column(String(20), default="v1.0", nullable=False)
    effective_from = Column(DateTime, nullable=False)
    effective_to = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    approved_by = Column(String(100), nullable=True)

    parameters = relationship("QualitySpecificationParameter", back_populates="specification", cascade="all, delete-orphan")

class QualitySpecificationParameter(Base, TimestampMixin):
    __tablename__ = "quality_specification_parameters"

    specification_id = Column(String(36), ForeignKey("quality_specifications.id", ondelete="CASCADE"), nullable=False, index=True)
    parameter_code = Column(String(50), nullable=False) # MOISTURE, FOREIGN_MATTER, BROKEN, DAMAGED, STARCH, ABV, PH
    parameter_name = Column(String(100), nullable=False)
    uom = Column(String(20), default="%", nullable=False)
    min_value = Column(Numeric(10, 4), nullable=True)
    max_value = Column(Numeric(10, 4), nullable=True)
    target_value = Column(Numeric(10, 4), nullable=True)
    is_mandatory = Column(Boolean, default=True, nullable=False)

    specification = relationship("QualitySpecification", back_populates="parameters")

class QualitySample(Base, TimestampMixin):
    __tablename__ = "quality_samples"

    sample_number = Column(String(50), unique=True, nullable=False, index=True)
    plant_code = Column(String(50), default="BOKARO", nullable=False)
    sample_type = Column(String(30), nullable=False) # GRAIN_RECEIPT, PRODUCTION_OUTPUT
    receipt_id = Column(String(36), ForeignKey("goods_receipts.id"), nullable=True, index=True)
    production_run_id = Column(String(36), ForeignKey("production_runs.id"), nullable=True, index=True)

    sample_date = Column(DateTime, nullable=False, index=True)
    sampler_name = Column(String(100), nullable=True)
    lab_name = Column(String(100), default="Distillery Quality Control Lab", nullable=True)
    test_method = Column(String(100), nullable=True)

    spec_version_id = Column(String(36), ForeignKey("quality_specifications.id"), nullable=True)

    status = Column(String(30), default="PENDING", nullable=False, index=True)
    # PENDING -> ACCEPTED / ACCEPTED_WITH_DEVIATION / REJECTED
    decision_by = Column(String(100), nullable=True)
    decision_at = Column(DateTime, nullable=True)
    deviation_reason = Column(Text, nullable=True)
    remarks = Column(Text, nullable=True)

    receipt = relationship("GoodsReceipt", back_populates="quality_samples")
    results = relationship("QualityResult", back_populates="sample", cascade="all, delete-orphan")

class QualityResult(Base, TimestampMixin):
    __tablename__ = "quality_results"

    sample_id = Column(String(36), ForeignKey("quality_samples.id", ondelete="CASCADE"), nullable=False, index=True)
    parameter_code = Column(String(50), nullable=False, index=True)
    parameter_name = Column(String(100), nullable=False)
    numeric_value = Column(Numeric(10, 4), nullable=True)
    text_value = Column(String(200), nullable=True)
    uom = Column(String(20), nullable=False)
    method = Column(String(100), nullable=True)
    is_passed = Column(Boolean, default=True, nullable=False)
    notes = Column(String(255), nullable=True)

    sample = relationship("QualitySample", back_populates="results")

