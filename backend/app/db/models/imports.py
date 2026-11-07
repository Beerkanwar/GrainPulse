from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin

class ImportBatch(Base, TimestampMixin):
    __tablename__ = "import_batches"

    plant_code = Column(String(50), default="BOKARO", nullable=False)
    import_type = Column(String(50), nullable=False, index=True)
    # grain_receipts, quality_results, opening_inventory, grain_issues, production_runs, production_inputs, utility_readings, rate_master

    filename = Column(String(255), nullable=False)
    file_checksum = Column(String(64), nullable=False, index=True) # SHA-256
    idempotency_key = Column(String(100), unique=True, nullable=False, index=True)

    total_rows = Column(Integer, default=0, nullable=False)
    valid_rows = Column(Integer, default=0, nullable=False)
    warning_rows = Column(Integer, default=0, nullable=False)
    error_rows = Column(Integer, default=0, nullable=False)

    status = Column(String(30), default="UPLOADED", nullable=False, index=True)
    # UPLOADED -> PREVIEW_READY -> COMMITTED / REJECTED

    committed_by = Column(String(100), nullable=True)
    committed_at = Column(DateTime, nullable=True)
    error_report_file = Column(String(255), nullable=True)

    rows = relationship("ImportRow", back_populates="batch", cascade="all, delete-orphan")

class ImportRow(Base, TimestampMixin):
    __tablename__ = "import_rows"

    batch_id = Column(String(36), ForeignKey("import_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    row_number = Column(Integer, nullable=False)
    source_id = Column(String(100), nullable=True, index=True)
    raw_payload = Column(Text, nullable=False) # JSON formatted row dictionary
    status = Column(String(30), default="VALID", nullable=False) # VALID, WARNING, ERROR, COMMITTED
    error_message = Column(Text, nullable=True)

    batch = relationship("ImportBatch", back_populates="rows")

