import pytest
from decimal import Decimal
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi import HTTPException

from app.db.base import Base
from app.db.models.plant import Plant
from app.db.models.user import User, Role
from app.db.models.masters import GrainType, StorageLocation, Supplier, Product
from app.db.models.procurement import GoodsReceipt
from app.db.models.inventory import StockBalance, StockMovement, InventoryLot
from app.db.models.production import ProductionRun
from app.modules.inventory.service import (
    post_goods_receipt, issue_stock_to_production, get_or_create_stock_balance
)

@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    # Seed minimal entities
    plant = Plant(code="BOKARO", name="Bokaro Plant", active=True)
    grain = GrainType(code="BROKEN_RICE", name="Broken Rice", default_uom="KG", standard_moisture_pct=Decimal("14.0"), plant_code="BOKARO")
    silo = StorageLocation(code="WH-SILO-01", name="Silo 1", location_type="AVAILABLE", capacity_mt=Decimal("5000"), active=True, plant_code="BOKARO")
    supplier = Supplier(code="SUP-001", name="Kisan Agro Traders", active=True, plant_code="BOKARO")
    product = Product(code="FUEL_ETHANOL", name="Fuel Ethanol", product_family="ETHANOL", uom="L", standard_abv_pct=Decimal("99.6"), plant_code="BOKARO")

    session.add_all([plant, grain, silo, supplier, product])
    session.commit()

    yield session
    session.close()

def test_tc006_and_tc008_stock_roll_forward_and_mwa(db_session):
    """
    TC-006 & TC-008:
    1. Opening balance: 10,000 kg @ ₹25.00/kg
    2. Post Receipt: 27,060 kg @ ₹28.6955/kg
    3. New Available Balance = 37,060 kg
    4. Issue to production: 18,500 kg
    5. Closing Balance = 18,560 kg
    """
    grain = db_session.query(GrainType).first()
    silo = db_session.query(StorageLocation).first()
    supplier = db_session.query(Supplier).first()

    mock_user = User(username="test_stores", email="stores@test.com", full_name="Stores User", hashed_password="pw")

    # 1. Opening balance
    balance = get_or_create_stock_balance(db_session, grain.id, silo.id)
    balance.available_quantity_kg = Decimal("10000.0000")
    balance.moving_weighted_average_cost = Decimal("25.0000")
    db_session.commit()

    # 2. Receipt
    plant_date = db_session.query(Plant).first().created_at
    receipt = GoodsReceipt(
        grn_number="GRN-2026-00001",
        plant_code="BOKARO",
        supplier_id=supplier.id,
        grain_type_id=grain.id,
        storage_location_id=silo.id,
        vehicle_number="JH09AB1234",
        weighbridge_ticket="WB-001",
        gross_weight_kg=Decimal("42180.0000"),
        tare_weight_kg=Decimal("15120.0000"),
        net_weight_kg=Decimal("27060.0000"),
        accepted_weight_kg=Decimal("27060.0000"),
        rejected_weight_kg=Decimal("0.0000"),
        receipt_date=plant_date,
        status="ACCEPTED",
        eligible_landed_amount=Decimal("776500.00"),
        landed_cost_per_kg=Decimal("28.6955")
    )
    db_session.add(receipt)
    db_session.commit()

    # Post receipt
    movement = post_goods_receipt(db_session, receipt.id, silo.id, mock_user)
    assert movement.movement_type == "RECEIPT_ACCEPTED"
    assert movement.quantity_kg == Decimal("27060.0000")

    db_session.refresh(balance)
    assert balance.available_quantity_kg == Decimal("37060.0000")

    # Check MWA: ((10,000 * 25) + (27,060 * 28.6955)) / 37,060 = (250,000 + 776,500.23) / 37,060 = 27.6983
    expected_mwa = (Decimal("1026500.23") / Decimal("37060.0000")).quantize(Decimal("0.0001"))
    assert balance.moving_weighted_average_cost == expected_mwa

    # 3. Issue to production: 18,500 kg
    issue_mov = issue_stock_to_production(
        db=db_session,
        grain_type_id=grain.id,
        location_id=silo.id,
        quantity_kg=Decimal("18500.0000"),
        run_id="RUN-TEST-001",
        lot_id=None,
        user=mock_user
    )
    assert issue_mov.movement_type == "ISSUE_PRODUCTION"
    assert issue_mov.quantity_kg == Decimal("18500.0000")

    db_session.refresh(balance)
    assert balance.available_quantity_kg == Decimal("18560.0000")

def test_tc007_negative_stock_rejection(db_session):
    """TC-007: Issue quantity exceeds available balance -> must raise HTTPException(400)"""
    grain = db_session.query(GrainType).first()
    silo = db_session.query(StorageLocation).first()
    mock_user = User(username="test_stores", email="stores@test.com", full_name="Stores User", hashed_password="pw")

    balance = get_or_create_stock_balance(db_session, grain.id, silo.id)
    balance.available_quantity_kg = Decimal("5000.0000")
    db_session.commit()

    # Attempt to issue 6000 kg when only 5000 kg is available
    with pytest.raises(HTTPException) as exc:
        issue_stock_to_production(
            db=db_session,
            grain_type_id=grain.id,
            location_id=silo.id,
            quantity_kg=Decimal("6000.0000"),
            run_id="RUN-TEST-OVERDRAW",
            lot_id=None,
            user=mock_user
        )
    assert exc.value.status_code == 400
    assert "Insufficient available stock" in exc.value.detail

    # Verify balance was NOT decremented
    db_session.refresh(balance)
    assert balance.available_quantity_kg == Decimal("5000.0000")

def test_tc004_qc_reject_blocks_stock_posting(db_session):
    """TC-004: Rejected receipt cannot be posted to available stock"""
    grain = db_session.query(GrainType).first()
    silo = db_session.query(StorageLocation).first()
    supplier = db_session.query(Supplier).first()
    mock_user = User(username="test_stores", email="stores@test.com", full_name="Stores User", hashed_password="pw")

    receipt = GoodsReceipt(
        grn_number="GRN-REJECT-001",
        plant_code="BOKARO",
        supplier_id=supplier.id,
        grain_type_id=grain.id,
        vehicle_number="JH09AB9999",
        weighbridge_ticket="WB-999",
        gross_weight_kg=Decimal("40000"),
        tare_weight_kg=Decimal("15000"),
        net_weight_kg=Decimal("25000"),
        accepted_weight_kg=Decimal("0"),
        rejected_weight_kg=Decimal("25000"),
        receipt_date=db_session.query(Plant).first().created_at,
        status="REJECTED" # QC rejected
    )
    db_session.add(receipt)
    db_session.commit()

    with pytest.raises(HTTPException) as exc:
        post_goods_receipt(db_session, receipt.id, silo.id, mock_user)
    assert exc.value.status_code == 400
    assert "Material must be QC ACCEPTED" in exc.value.detail
