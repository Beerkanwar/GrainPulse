from sqlalchemy import Column, String, Boolean, Numeric, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.db.base import Base, TimestampMixin

class Supplier(Base, TimestampMixin):
    __tablename__ = "suppliers"

    code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False, index=True)
    category = Column(String(50), default="GRAIN_SUPPLIER", nullable=False) # GRAIN_SUPPLIER, TRANSPORTER, CHEMICAL_SUPPLIER, OTHER
    gstin = Column(String(20), nullable=True, index=True)
    sap_vendor_code = Column(String(50), nullable=True, index=True)
    contact_person = Column(String(100), nullable=True)
    contact_phone = Column(String(30), nullable=True)
    contact_email = Column(String(100), nullable=True)
    address = Column(Text, nullable=True)
    state = Column(String(100), default="Jharkhand", nullable=True)
    payment_terms = Column(String(100), nullable=True)
    active = Column(Boolean, default=True, nullable=False)
    plant_code = Column(String(50), default="BOKARO", nullable=False)

    receipts = relationship("GoodsReceipt", back_populates="supplier")

class GrainType(Base, TimestampMixin):
    __tablename__ = "grain_types"

    code = Column(String(50), unique=True, nullable=False, index=True) # BROKEN_RICE, MAIZE, etc.
    name = Column(String(100), nullable=False)
    default_uom = Column(String(20), default="KG", nullable=False)
    standard_moisture_pct = Column(Numeric(6, 2), default=14.00, nullable=False)
    standard_starch_pct = Column(Numeric(6, 2), default=65.00, nullable=True)
    active = Column(Boolean, default=True, nullable=False)
    plant_code = Column(String(50), default="BOKARO", nullable=False)

    receipts = relationship("GoodsReceipt", back_populates="grain_type")

class Product(Base, TimestampMixin):
    __tablename__ = "products"

    code = Column(String(50), unique=True, nullable=False, index=True) # FUEL_ETHANOL, ENA, etc.
    name = Column(String(100), nullable=False)
    product_family = Column(String(50), default="ETHANOL", nullable=False)
    uom = Column(String(20), default="L", nullable=False) # L / KL
    standard_abv_pct = Column(Numeric(5, 2), default=99.60, nullable=False)
    costing_enabled = Column(Boolean, default=True, nullable=False) # ENA can be false until approved
    active = Column(Boolean, default=True, nullable=False)
    plant_code = Column(String(50), default="BOKARO", nullable=False)

class StorageLocation(Base, TimestampMixin):
    __tablename__ = "storage_locations"

    code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    location_type = Column(String(50), default="AVAILABLE", nullable=False) # RECEIVING, QUARANTINE, AVAILABLE, PRODUCTION, REJECTED, DDGS
    capacity_mt = Column(Numeric(12, 3), nullable=True)
    active = Column(Boolean, default=True, nullable=False)
    plant_code = Column(String(50), default="BOKARO", nullable=False)

class UomConversion(Base, TimestampMixin):
    __tablename__ = "uom_conversions"

    from_uom = Column(String(20), nullable=False)
    to_uom = Column(String(20), nullable=False)
    factor = Column(Numeric(18, 6), nullable=False)
    effective_from = Column(DateTime, nullable=True)
    effective_to = Column(DateTime, nullable=True)

class InputItem(Base, TimestampMixin):
    __tablename__ = "input_items"

    code = Column(String(50), unique=True, nullable=False, index=True) # ENZ-ALPHA, ENZ-GLUCO, YEAST, UREA, ANTIFOAM, CAUSTIC, ACID
    name = Column(String(100), nullable=False)
    category = Column(String(50), nullable=False) # ENZYME, YEAST, NUTRIENT, CHEMICAL, CONSUMABLE
    uom = Column(String(20), default="KG", nullable=False)
    active = Column(Boolean, default=True, nullable=False)
    plant_code = Column(String(50), default="BOKARO", nullable=False)

    rates = relationship("InputRate", back_populates="item")

class InputRate(Base, TimestampMixin):
    __tablename__ = "input_rates"

    item_id = Column(String(36), ForeignKey("input_items.id"), nullable=False, index=True)
    rate = Column(Numeric(18, 4), nullable=False) # Cost per UOM
    currency = Column(String(10), default="INR", nullable=False)
    uom = Column(String(20), nullable=False)
    effective_from = Column(DateTime, nullable=False)
    effective_to = Column(DateTime, nullable=True)
    approved_by = Column(String(100), nullable=True)
    source_document = Column(String(100), nullable=True)

    item = relationship("InputItem", back_populates="rates")

