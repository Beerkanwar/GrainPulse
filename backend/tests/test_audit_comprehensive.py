import pytest
from decimal import Decimal
from datetime import datetime, date, timezone, timedelta
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.db.models.user import User, Role
from app.db.models.masters import Supplier, GrainType, StorageLocation, Product, InputItem, InputRate
from app.db.models.procurement import GoodsReceipt
from app.db.models.quality import QualitySample, QualityResult
from app.db.models.inventory import StockBalance, StockMovement, InventoryLot
from app.db.models.production import ProductionRun, ProductionInput, ProductionOutput
from app.db.models.utilities import UtilityMeter, UtilityReading, UtilityTariff
from app.db.models.costing import CostCalculation, PeriodLock
from app.db.models.audit import AuditEvent

from app.modules.procurement.service import calculate_net_weight, calculate_landed_amount, calculate_landed_cost_per_kg
from app.modules.inventory.service import calculate_new_mwa, get_or_create_stock_balance, post_goods_receipt, issue_stock_to_production
from app.modules.production.service import calculate_production_output_volumes
from app.modules.costing.service import execute_production_costing
from app.modules.imports.service import parse_and_validate_csv
from app.core.governance import check_period_not_locked
from app.core.rbac import has_permission, PermissionEnum, RoleEnum

@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()

@pytest.fixture
def test_users(db: Session):
    admin = db.query(User).filter(User.username == "admin").first()
    stores = db.query(User).filter(User.username == "stores").first()
    qc = db.query(User).filter(User.username == "qc").first()
    prod = db.query(User).filter(User.username == "production").first()
    finance = db.query(User).filter(User.username == "finance").first()
    auditor = db.query(User).filter(User.username == "auditor").first()
    return {
        "admin": admin, "stores": stores, "qc": qc,
        "production": prod, "finance": finance, "auditor": auditor
    }

# ==============================================================================
# 1. GRAIN LANDED COST FORMULA AUDIT
# ==============================================================================

def test_audit_net_weight_and_landed_cost():
    # Net Weight = Gross - Tare
    gross = Decimal("42500.0000")
    tare = Decimal("14200.0000")
    net = calculate_net_weight(gross, tare)
    assert net == Decimal("28300.0000")

    # Invalid weights must be rejected
    with pytest.raises(HTTPException):
        calculate_net_weight(Decimal("14000"), Decimal("15000")) # gross < tare
    with pytest.raises(HTTPException):
        calculate_net_weight(Decimal("14000"), Decimal("14000")) # gross == tare
    with pytest.raises(HTTPException):
        calculate_net_weight(Decimal("-100"), Decimal("100")) # negative

    # Landed Cost = Base + Freight + Unloading + Non-Recoverable Tax - Discount
    # Recoverable GST must be EXCLUDED
    base_inv = Decimal("750000.00")
    freight = Decimal("18000.00")
    unloading = Decimal("2500.00")
    non_rec_tax = Decimal("0.00")
    rec_gst = Decimal("37500.00") # Must NOT be added to landed cost
    discount = Decimal("5000.00")

    landed_amt = calculate_landed_amount(
        invoice_base_amount=base_inv,
        freight_amount=freight,
        unloading_amount=unloading,
        non_recoverable_tax_amount=non_rec_tax,
        discount_amount=discount
    )
    expected_landed = Decimal("750000.00") + Decimal("18000.00") + Decimal("2500.00") - Decimal("5000.00")
    assert landed_amt == expected_landed # 765,500.00

    # Landed cost per kg = 765500 / 28300 = 27.0495
    cost_per_kg = calculate_landed_cost_per_kg(landed_amt, net)
    assert cost_per_kg == (expected_landed / net).quantize(Decimal("0.0001"))

# ==============================================================================
# 2. INVENTORY MOVING WEIGHTED AVERAGE (MWA) & STOCK LEDGER
# ==============================================================================

def test_audit_moving_weighted_average_calculation():
    # Start with 10,000 kg @ 25.0000 / kg (Valuation = 250,000)
    # Receipt 20,000 kg @ 28.0000 / kg (Valuation = 560,000)
    # Total Qty = 30,000 kg, Total Val = 810,000 -> New MWA = 27.0000 / kg
    new_mwa = calculate_new_mwa(
        old_qty=Decimal("10000.0000"),
        old_mwa=Decimal("25.0000"),
        new_qty=Decimal("20000.0000"),
        new_cost=Decimal("28.0000")
    )
    assert new_mwa == Decimal("27.0000")

    # Add receipt of 15,000 kg @ 26.5000 / kg
    # Total Qty = 45,000 kg, Total Val = 810,000 + 397,500 = 1,207,500 -> New MWA = 26.8333
    second_mwa = calculate_new_mwa(
        old_qty=Decimal("30000.0000"),
        old_mwa=new_mwa,
        new_qty=Decimal("15000.0000"),
        new_cost=Decimal("26.5000")
    )
    assert second_mwa == Decimal("26.8333")

# ==============================================================================
# 3. NEGATIVE INVENTORY & QUARANTINED LOT GUARDRAIL AUDIT
# ==============================================================================

def test_audit_negative_inventory_and_lot_quarantine(db: Session, test_users):
    stores_user = test_users["stores"]
    grain = db.query(GrainType).first()
    location = db.query(StorageLocation).filter(StorageLocation.location_type == "AVAILABLE").first()

    balance = get_or_create_stock_balance(db, grain.id, location.id)
    avail_qty = balance.available_quantity_kg

    # 1. Attempt to issue MORE than available stock must raise HTTPException 400
    with pytest.raises(HTTPException) as exc_info:
        issue_stock_to_production(
            db=db,
            grain_type_id=grain.id,
            location_id=location.id,
            quantity_kg=avail_qty + Decimal("50000.00"),
            run_id="TEST-RUN-OVERDRAFT",
            lot_id=None,
            user=stores_user
        )
    assert exc_info.value.status_code == 400
    assert "Insufficient available stock" in exc_info.value.detail

    # 2. Attempt to issue from a QUARANTINED lot must raise HTTPException 400
    quarantine_lot = InventoryLot(
        lot_code="LOT-QUARANTINE-AUDIT",
        plant_code="BOKARO",
        grain_type_id=grain.id,
        location_id=location.id,
        initial_quantity_kg=Decimal("1000.0000"),
        current_quantity_kg=Decimal("1000.0000"),
        landed_cost_per_kg=Decimal("27.5000"),
        status="QUARANTINE",
        created_by="system"
    )
    db.add(quarantine_lot)
    db.flush()

    with pytest.raises(HTTPException) as exc_lot:
        issue_stock_to_production(
            db=db,
            grain_type_id=grain.id,
            location_id=location.id,
            quantity_kg=Decimal("100.0000"),
            run_id="TEST-RUN-QUARANTINE",
            lot_id=quarantine_lot.id,
            user=stores_user
        )
    assert exc_lot.value.status_code == 400
    assert "Quarantined, rejected, or depleted material cannot be issued" in exc_lot.value.detail

# ==============================================================================
# 4. STANDARD-VOLUME AND ABV / KLAA CONVERSION AUDIT
# ==============================================================================

def test_audit_standard_volume_and_klaa():
    # 45,000 Standard Litres @ 99.6% ABV
    # Saleable KL = 45.0000
    # Saleable KLAA = 45.0000 * 0.996 = 44.8200
    kl, klaa = calculate_production_output_volumes(
        standard_volume_l=Decimal("45000.0000"),
        saleable_standard_volume_l=Decimal("45000.0000"),
        rejected_standard_volume_l=Decimal("0.0000"),
        abv_percent=Decimal("99.6")
    )
    assert kl == Decimal("45.0000")
    assert klaa == Decimal("44.8200")

    # When ABV is None -> KLAA is None (never defaulted to zero)
    kl_no_abv, klaa_no_abv = calculate_production_output_volumes(
        standard_volume_l=Decimal("30000.0000"),
        saleable_standard_volume_l=Decimal("30000.0000"),
        rejected_standard_volume_l=Decimal("0.0000"),
        abv_percent=None
    )
    assert kl_no_abv == Decimal("30.0000")
    assert klaa_no_abv is None

    # Invalid ABV (> 100% or < 0%) must raise HTTPException 400
    with pytest.raises(HTTPException):
        calculate_production_output_volumes(Decimal("10000"), Decimal("10000"), abv_percent=Decimal("105.0"))
    with pytest.raises(HTTPException):
        calculate_production_output_volumes(Decimal("10000"), Decimal("10000"), abv_percent=Decimal("-5.0"))

# ==============================================================================
# 5. VARIABLE MANUFACTURING COSTING AUDIT
# ==============================================================================

def test_audit_variable_manufacturing_cost(db: Session, test_users):
    finance_user = test_users["finance"]
    # Pick a costed production run
    run = db.query(ProductionRun).filter(ProductionRun.status == "COSTED").first()
    assert run is not None

    calc = execute_production_costing(db, run.id, finance_user)

    # 1. Verify direct material cost is sum of grain + chemicals + enzymes + other
    expected_direct = (
        calc.grain_cost + calc.chemicals_cost + calc.enzymes_cost + calc.other_consumables_cost
    )
    assert calc.direct_material_cost == expected_direct

    # 2. Verify utility cost is sum of steam + electricity + water + boiler fuel
    expected_utility = (
        calc.steam_cost + calc.electricity_cost + calc.water_cost + calc.boiler_fuel_cost
    )
    assert calc.utility_cost == expected_utility

    # 3. Verify total variable mfg cost = direct materials + utilities
    expected_mfg = expected_direct + expected_utility
    assert calc.variable_manufacturing_cost == expected_mfg

    # 4. Verify cost per KL = variable_mfg_cost / saleable_kl
    if calc.saleable_kl and calc.saleable_kl > Decimal("0"):
        expected_per_kl = (expected_mfg / calc.saleable_kl).quantize(Decimal("0.01"))
        assert calc.cost_per_kl == expected_per_kl

    # 5. Verify cost per KLAA = variable_mfg_cost / saleable_klaa
    if calc.saleable_klaa and calc.saleable_klaa > Decimal("0"):
        expected_per_klaa = (expected_mfg / calc.saleable_klaa).quantize(Decimal("0.01"))
        assert calc.cost_per_klaa == expected_per_klaa

    # 6. Verify grain intensity = grain_kg / saleable_kl
    grain_input = next((inp for inp in run.inputs if inp.input_type == "GRAIN"), None)
    if grain_input and calc.saleable_kl > Decimal("0"):
        expected_grain_intensity = (Decimal(str(grain_input.quantity)) / calc.saleable_kl).quantize(Decimal("0.0001"))
        assert calc.grain_kg_per_kl == expected_grain_intensity

# ==============================================================================
# 6. FINANCIAL PERIOD LOCK ENFORCEMENT AUDIT
# ==============================================================================

def test_audit_financial_period_locking(db: Session, test_users):
    finance_user = test_users["finance"]
    stores_user = test_users["stores"]

    # Create an active locked period
    start_dt = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    end_dt = datetime(2025, 1, 31, 23, 59, 59, tzinfo=timezone.utc)

    # Clean up any existing lock
    db.query(PeriodLock).filter(PeriodLock.period_name == "AUDIT-TEST-JAN2025-LOCKED").delete()
    lock = PeriodLock(
        plant_code="BOKARO",
        period_name="AUDIT-TEST-JAN2025-LOCKED",
        period_start=start_dt,
        period_end=end_dt,
        status="LOCKED",
        locked_by="finance",
        locked_at=datetime.now(timezone.utc)
    )
    db.add(lock)
    db.commit()

    # 1. Target date inside locked period must be rejected
    test_date_inside = datetime(2025, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
    with pytest.raises(HTTPException) as exc_lock:
        check_period_not_locked(db, test_date_inside)
    assert exc_lock.value.status_code == 400
    assert "is LOCKED by Finance" in exc_lock.value.detail

    # 2. Target date outside locked period must succeed
    test_date_outside = datetime(2025, 2, 1, 12, 0, 0, tzinfo=timezone.utc)
    check_period_not_locked(db, test_date_outside) # Should not raise

    # Cleanup
    db.delete(lock)
    db.commit()

# ==============================================================================
# 7. CSV IMPORT DUPLICATE PREVENTION AUDIT
# ==============================================================================

def test_audit_csv_import_duplicate_detection(db: Session, test_users):
    admin_user = test_users["admin"]
    sup = db.query(Supplier).first()
    grain = db.query(GrainType).first()

    # Create a CSV with DUPLICATE weighbridge tickets in the same batch
    csv_content = f"""source_id,receipt_date,supplier_code,grain_type_code,vehicle_number,gross_weight_kg,tare_weight_kg,weighbridge_ticket
ROW-1,2026-11-01,{sup.code},{grain.code},JH09AA1111,40000,14000,WB-AUDIT-DUP-01
ROW-2,2026-11-01,{sup.code},{grain.code},JH09AA2222,41000,14000,WB-AUDIT-DUP-01
"""
    file_bytes = csv_content.encode("utf-8")
    batch = parse_and_validate_csv(
        db=db,
        import_type="grain_receipts",
        file_bytes=file_bytes,
        filename="test_duplicates.csv",
        user=admin_user
    )

    # First row should be valid, second row must be marked ERROR due to duplicate WB ticket
    assert batch.total_rows == 2
    assert batch.valid_rows == 1
    assert batch.error_rows == 1

# ==============================================================================
# 8. ROLE-BASED ACCESS CONTROL (RBAC) MATRIX AUDIT
# ==============================================================================

def test_audit_rbac_authorization_matrix():
    # Stores Manager: CAN create/submit receipt, CAN post receipt; CANNOT lock period or approve QC
    assert has_permission(["Stores Manager"], PermissionEnum.RECEIPTS_CREATE) is True
    assert has_permission(["Stores Manager"], PermissionEnum.INVENTORY_POST_RECEIPT) is True
    assert has_permission(["Stores Manager"], PermissionEnum.PERIOD_LOCK) is False
    assert has_permission(["Stores Manager"], PermissionEnum.QUALITY_APPROVE) is False

    # Production Supervisor: CAN create/submit run; CANNOT approve run, post receipt, or lock period
    assert has_permission(["Production Supervisor"], PermissionEnum.PRODUCTION_CREATE) is True
    assert has_permission(["Production Supervisor"], PermissionEnum.PRODUCTION_APPROVE) is False
    assert has_permission(["Production Supervisor"], PermissionEnum.INVENTORY_POST_RECEIPT) is False
    assert has_permission(["Production Supervisor"], PermissionEnum.PERIOD_LOCK) is False

    # QC Manager: CAN view & approve QC; CANNOT post receipts, lock period, or create production runs
    assert has_permission(["QC Manager"], PermissionEnum.QUALITY_APPROVE) is True
    assert has_permission(["QC Manager"], PermissionEnum.PERIOD_LOCK) is False
    assert has_permission(["QC Manager"], PermissionEnum.PRODUCTION_CREATE) is False

    # Finance Manager: CAN lock period, approve cost policy; CANNOT create goods receipts
    assert has_permission(["Finance Manager"], PermissionEnum.PERIOD_LOCK) is True
    assert has_permission(["Finance Manager"], PermissionEnum.COSTING_APPROVE_POLICY) is True
    assert has_permission(["Finance Manager"], PermissionEnum.RECEIPTS_CREATE) is False

    # Auditor: CAN view and export; CANNOT create or edit ANY transaction
    assert has_permission(["Auditor"], PermissionEnum.ANALYTICS_VIEW) is True
    assert has_permission(["Auditor"], PermissionEnum.AUDIT_VIEW) is True
    assert has_permission(["Auditor"], PermissionEnum.RECEIPTS_CREATE) is False
    assert has_permission(["Auditor"], PermissionEnum.PRODUCTION_CREATE) is False
    assert has_permission(["Auditor"], PermissionEnum.PERIOD_LOCK) is False
    assert has_permission(["Auditor"], PermissionEnum.INVENTORY_RECORD_MOVEMENT) is False

# ==============================================================================
# 9. AUDIT HISTORY IMMUTABILITY
# ==============================================================================

def test_audit_history_recording(db: Session):
    # Verify that AuditEvent records capture actor, action, entity_type, before/after states
    events = db.query(AuditEvent).order_by(AuditEvent.timestamp.desc()).limit(15).all()
    assert len(events) > 0
    valid_actions = {
        "CREATE", "UPDATE", "SUBMIT", "APPROVE", "POST", "ISSUE",
        "CALCULATE_COST", "LOGIN", "EXPORT", "LOCK", "REOPEN"
    }
    for ev in events:
        assert ev.actor_username is not None
        assert ev.action in valid_actions
        assert ev.entity_type is not None
        assert ev.timestamp is not None

def test_audit_event_immutability(db: Session):
    # Verify AuditEvent rows cannot be modified or deleted
    event = db.query(AuditEvent).first()
    if event:
        with pytest.raises(ValueError, match="strictly immutable"):
            event.reason = "Tampered reason"
            db.flush()
        db.rollback()

def test_gstin_format_validation():
    from app.modules.masters.router import SupplierCreate
    # Valid Indian GSTIN
    valid_supplier = SupplierCreate(code="SUP-TEST", name="Test Agro", gstin="20AAACB1234F1Z5")
    assert valid_supplier.gstin == "20AAACB1234F1Z5"

    # Invalid GSTIN should raise validation error
    with pytest.raises(ValueError, match="Invalid Indian GSTIN"):
        SupplierCreate(code="SUP-TEST", name="Test Agro", gstin="INVALID_GSTIN_123")

def test_auth_lockout_configuration():
    from app.modules.auth.router import MAX_FAILED_ATTEMPTS, LOCKOUT_DURATION_SECONDS
    assert MAX_FAILED_ATTEMPTS == 5
    assert LOCKOUT_DURATION_SECONDS == 900
