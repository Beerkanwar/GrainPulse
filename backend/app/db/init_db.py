from datetime import datetime, timezone, timedelta
from decimal import Decimal
import secrets
from sqlalchemy.orm import Session
from app.db.base import Base
from app.db.session import engine
from app.core.config import settings
from app.core.security import get_password_hash
from app.core.rbac import RoleEnum
from app.db.models import (
    Plant, User, Role, Supplier, GrainType, Product, StorageLocation,
    InputItem, InputRate, UtilityMeter, UtilityTariff,
    QualitySpecification, QualitySpecificationParameter,
    CostPolicyVersion
)

def init_database(db: Session):
    # Create all database tables
    Base.metadata.create_all(bind=engine)

    # 1. Seed Plant
    plant = db.query(Plant).filter(Plant.code == "BOKARO").first()
    if not plant:
        plant = Plant(
            code="BOKARO",
            name="Bokaro Spirits & Allied Industries Plant",
            timezone="Asia/Kolkata",
            currency="INR",
            active=True
        )
        db.add(plant)
        db.commit()

    # 2. Seed Roles
    roles_dict = {}
    for r in RoleEnum:
        role_obj = db.query(Role).filter(Role.name == r.value).first()
        if not role_obj:
            role_obj = Role(name=r.value, description=f"{r.value} role for GrainPulse")
            db.add(role_obj)
            db.commit()
            db.refresh(role_obj)
        roles_dict[r.value] = role_obj

    # 3. Seed Users for each role
    if settings.SEED_DEMO_DATA:
        seed_users = [
            ("admin@bsaipl.com", "admin", "admin123", "System Administrator", RoleEnum.ADMIN.value, True),
            ("planthead@bsaipl.com", "planthead", "planthead123", "Rajesh Sharma (Plant Head)", RoleEnum.PLANT_HEAD.value, False),
            ("procurement@bsaipl.com", "procurement", "procure123", "Amit Kumar (Procurement Manager)", RoleEnum.PROCUREMENT.value, False),
            ("stores@bsaipl.com", "stores", "stores123", "Suresh Verma (Stores Manager)", RoleEnum.STORES.value, False),
            ("qc@bsaipl.com", "qc", "qc123", "Dr. Priya Singh (QC Manager)", RoleEnum.QC.value, False),
            ("production@bsaipl.com", "production", "prod123", "Vikram Yadav (Production Supervisor)", RoleEnum.PRODUCTION.value, False),
            ("utilities@bsaipl.com", "utilities", "util123", "Manoj Tiwari (Utilities Operator)", RoleEnum.UTILITIES.value, False),
            ("finance@bsaipl.com", "finance", "finance123", "Anil Agarwal (Finance Controller)", RoleEnum.FINANCE.value, False),
            ("auditor@bsaipl.com", "auditor", "audit123", "Internal Audit Team", RoleEnum.AUDITOR.value, False),
        ]

        for email, username, password, full_name, role_name, is_super in seed_users:
            user_obj = db.query(User).filter(User.username == username).first()
            if not user_obj:
                user_obj = User(
                    username=username,
                    email=email,
                    full_name=full_name,
                    hashed_password=get_password_hash(password),
                    plant_code="BOKARO",
                    is_active=True,
                    is_superuser=is_super
                )
                user_obj.roles.append(roles_dict[role_name])
                db.add(user_obj)
                db.commit()
    else:
        # In non-demo mode, ensure at least one administrative account exists if none present
        admin_count = db.query(User).filter(User.is_superuser == True).count()
        if admin_count == 0:
            initial_password = secrets.token_urlsafe(16)
            admin_user = User(
                username="admin",
                email="admin@bsaipl.com",
                full_name="System Administrator",
                hashed_password=get_password_hash(initial_password),
                plant_code="BOKARO",
                is_active=True,
                is_superuser=True
            )
            admin_user.roles.append(roles_dict[RoleEnum.ADMIN.value])
            db.add(admin_user)
            db.commit()
            print(f"[SECURITY] Created initial system administrator account: username='admin', password='{initial_password}'")

    # 4. Seed Grain Types
    grain_types_data = [
        ("BROKEN_RICE", "Broken Rice", Decimal("14.00"), Decimal("68.00")),
        ("MAIZE", "Maize / Corn", Decimal("14.00"), Decimal("65.00")),
    ]
    for code, name, moisture, starch in grain_types_data:
        if not db.query(GrainType).filter(GrainType.code == code).first():
            db.add(GrainType(
                code=code,
                name=name,
                default_uom="KG",
                standard_moisture_pct=moisture,
                standard_starch_pct=starch,
                active=True,
                plant_code="BOKARO"
            ))
    db.commit()

    # 5. Seed Products
    products_data = [
        ("FUEL_ETHANOL", "Fuel Grade Ethanol", "ETHANOL", "L", Decimal("99.60"), True),
        ("ENA", "Extra Neutral Alcohol", "ENA", "L", Decimal("96.00"), False),
    ]
    for code, name, family, uom, abv, costing_en in products_data:
        if not db.query(Product).filter(Product.code == code).first():
            db.add(Product(
                code=code,
                name=name,
                product_family=family,
                uom=uom,
                standard_abv_pct=abv,
                costing_enabled=costing_en,
                active=True,
                plant_code="BOKARO"
            ))
    db.commit()

    # 6. Seed Storage Locations
    locations_data = [
        ("WH-SILO-01", "Grain Silo 01", "AVAILABLE", Decimal("5000.000")),
        ("WH-SILO-02", "Grain Silo 02", "AVAILABLE", Decimal("5000.000")),
        ("WH-QUARANTINE", "Weighbridge Quarantine Yard", "QUARANTINE", Decimal("1000.000")),
        ("WH-REJECT", "Rejected Material Holding Shed", "REJECTED", Decimal("500.000")),
        ("WH-DDGS-01", "DDGS Storage Shed 01", "DDGS", Decimal("3000.000")),
    ]
    for code, name, l_type, cap in locations_data:
        if not db.query(StorageLocation).filter(StorageLocation.code == code).first():
            db.add(StorageLocation(
                code=code,
                name=name,
                location_type=l_type,
                capacity_mt=cap,
                active=True,
                plant_code="BOKARO"
            ))
    db.commit()

    # 7. Seed Input Items and Rates
    input_items_data = [
        ("ENZ-ALPHA", "Alpha Amylase Enzyme", "ENZYME", "KG", Decimal("185.00")),
        ("ENZ-GLUCO", "Gluco Amylase Enzyme", "ENZYME", "KG", Decimal("210.00")),
        ("YEAST", "Distillers Active Dry Yeast", "YEAST", "KG", Decimal("450.00")),
        ("NUTRIENT-UREA", "Fermentation Nutrient (Urea)", "NUTRIENT", "KG", Decimal("12.50")),
        ("ANTIFOAM", "Process Antifoam", "CHEMICAL", "KG", Decimal("145.00")),
        ("CIP-CAUSTIC", "Caustic Soda Flakes (CIP)", "CHEMICAL", "KG", Decimal("48.00")),
    ]
    now_utc = datetime.now(timezone.utc)
    for code, name, cat, uom, rate in input_items_data:
        item = db.query(InputItem).filter(InputItem.code == code).first()
        if not item:
            item = InputItem(code=code, name=name, category=cat, uom=uom, active=True, plant_code="BOKARO")
            db.add(item)
            db.commit()
            db.refresh(item)
            # Add initial rate
            db.add(InputRate(
                item_id=item.id,
                rate=rate,
                currency="INR",
                uom=uom,
                effective_from=now_utc - timedelta(days=365),
                approved_by="finance@bsaipl.com",
                source_document="ANNUAL-RATE-CARD-2026"
            ))
    db.commit()

    # 8. Seed Utility Meters and Tariffs
    meters_data = [
        ("MTR-STM-01", "Boiler Main Steam Header Meter", "STEAM", "MT", Decimal("2450.00")),
        ("MTR-PWR-GRID", "State Electricity Board Main Grid Meter", "ELECTRICITY_GRID", "KWH", Decimal("7.20")),
        ("MTR-PWR-CAPTIVE", "6.5 MW Co-gen Turbine Electricity Meter", "ELECTRICITY_CAPTIVE", "KWH", Decimal("4.80")),
        ("MTR-PWR-EXPORT", "Grid Export Electricity Meter", "ELECTRICITY_EXPORT", "KWH", Decimal("3.60")),
        ("MTR-WTR-01", "Distillery Process Water Inflow Meter", "WATER", "M3", Decimal("18.00")),
    ]
    for m_code, m_name, u_type, uom, tariff in meters_data:
        meter = db.query(UtilityMeter).filter(UtilityMeter.meter_code == m_code).first()
        if not meter:
            meter = UtilityMeter(
                meter_code=m_code,
                plant_code="BOKARO",
                meter_name=m_name,
                utility_type=u_type,
                uom=uom,
                is_active=True
            )
            db.add(meter)
            # Add tariff
            db.add(UtilityTariff(
                plant_code="BOKARO",
                utility_type=u_type,
                rate=tariff,
                currency="INR",
                uom=uom,
                effective_from=now_utc - timedelta(days=365),
                approved_by="finance@bsaipl.com",
                is_active=True,
                source_document="APPROVED-UTILITY-TARIFF-2026"
            ))
    db.commit()

    # 9. Seed Quality Specifications
    rice = db.query(GrainType).filter(GrainType.code == "BROKEN_RICE").first()
    if rice and not db.query(QualitySpecification).filter(QualitySpecification.grain_type_id == rice.id).first():
        spec = QualitySpecification(
            plant_code="BOKARO",
            grain_type_id=rice.id,
            version="v1.0",
            effective_from=now_utc - timedelta(days=365),
            is_active=True,
            approved_by="qc@bsaipl.com"
        )
        db.add(spec)
        db.commit()
        db.refresh(spec)

        params = [
            ("MOISTURE", "Moisture Content", "%", Decimal("0.0"), Decimal("14.0"), Decimal("12.5"), True),
            ("FOREIGN_MATTER", "Foreign Matter / Inorganic Dirt", "%", Decimal("0.0"), Decimal("2.0"), Decimal("0.5"), True),
            ("BROKEN_GRAINS", "Broken Grain Percentage", "%", Decimal("70.0"), Decimal("100.0"), Decimal("85.0"), True),
            ("DAMAGED_GRAINS", "Damaged / Discolored Grains", "%", Decimal("0.0"), Decimal("5.0"), Decimal("2.0"), False),
            ("STARCH_CONTENT", "Total Available Starch", "%", Decimal("60.0"), Decimal("80.0"), Decimal("68.0"), True),
        ]
        for p_code, p_name, uom, p_min, p_max, p_tgt, req in params:
            db.add(QualitySpecificationParameter(
                specification_id=spec.id,
                parameter_code=p_code,
                parameter_name=p_name,
                uom=uom,
                min_value=p_min,
                max_value=p_max,
                target_value=p_tgt,
                is_mandatory=req
            ))
        db.commit()

    # 10. Seed Cost Policy Version
    if not db.query(CostPolicyVersion).filter(CostPolicyVersion.version_number == "CP-2026-v1.0").first():
        db.add(CostPolicyVersion(
            plant_code="BOKARO",
            version_number="CP-2026-v1.0",
            effective_from=now_utc - timedelta(days=365),
            include_freight=True,
            include_unloading=True,
            include_recoverable_gst=False, # Excluded per financial mandate
            byproduct_credit_mode="SEPARATE_CONTRIBUTION",
            mwa_valuation_enabled=True,
            is_active=True,
            approved_by="finance@bsaipl.com",
            approved_at=now_utc - timedelta(days=365),
            description="Initial approved costing policy for BSAIPL Bokaro plant"
        ))
        db.commit()

