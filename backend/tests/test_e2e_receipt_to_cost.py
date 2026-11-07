import pytest
from decimal import Decimal
from datetime import datetime, timezone, date, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db.models.plant import Plant
from app.db.models.user import User, Role
from app.db.models.masters import Supplier, GrainType, Product, StorageLocation, InputItem, InputRate
from app.db.models.procurement import GoodsReceipt
from app.db.models.quality import QualitySample, QualityResult, QualitySpecification, QualitySpecificationParameter
from app.db.models.inventory import StockBalance, StockMovement, InventoryLot
from app.db.models.production import ProductionRun, ProductionInput, ProductionOutput, DdgsRecord
from app.db.models.utilities import UtilityMeter, UtilityReading, UtilityTariff
from app.db.models.costing import CostPolicyVersion, CostCalculation

from app.modules.procurement.service import calculate_net_weight, calculate_landed_amount, calculate_landed_cost_per_kg
from app.modules.quality.service import record_sample_decision
from app.modules.inventory.service import post_goods_receipt, issue_stock_to_production, get_or_create_stock_balance
from app.modules.production.service import calculate_production_output_volumes
from app.modules.costing.service import execute_production_costing

@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    # Seed core entities
    now_utc = datetime.now(timezone.utc)
    plant = Plant(code="BOKARO", name="Bokaro Plant", active=True)
    supplier = Supplier(code="SUP-001", name="Kisan Agro Traders Pvt Ltd", active=True, plant_code="BOKARO")
    grain = GrainType(code="BROKEN_RICE", name="Broken Rice", default_uom="KG", standard_moisture_pct=Decimal("14.00"), plant_code="BOKARO")
    silo = StorageLocation(code="WH-SILO-01", name="Silo 01", location_type="AVAILABLE", capacity_mt=Decimal("5000"), active=True, plant_code="BOKARO")
    product = Product(code="FUEL_ETHANOL", name="Fuel Ethanol", product_family="ETHANOL", uom="L", standard_abv_pct=Decimal("99.60"), costing_enabled=True, active=True, plant_code="BOKARO")

    # Input items
    enzyme = InputItem(code="ENZ-ALPHA", name="Alpha Amylase", category="ENZYME", uom="KG", active=True, plant_code="BOKARO")
    session.add_all([plant, supplier, grain, silo, product, enzyme])
    session.commit()

    # Input rate
    session.add(InputRate(
        item_id=enzyme.id,
        rate=Decimal("185.0000"),
        currency="INR",
        uom="KG",
        effective_from=now_utc - timedelta(days=30),
        approved_by="finance@bsaipl.com"
    ))

    # Utility meters and tariffs
    steam_meter = UtilityMeter(meter_code="MTR-STM-01", plant_code="BOKARO", meter_name="Steam Header", utility_type="STEAM", uom="MT", is_active=True)
    power_meter = UtilityMeter(meter_code="MTR-PWR-01", plant_code="BOKARO", meter_name="Power Meter", utility_type="ELECTRICITY_CAPTIVE", uom="KWH", is_active=True)
    water_meter = UtilityMeter(meter_code="MTR-WTR-01", plant_code="BOKARO", meter_name="Water Inflow", utility_type="WATER", uom="M3", is_active=True)
    session.add_all([steam_meter, power_meter, water_meter])
    session.commit()

    session.add(UtilityTariff(plant_code="BOKARO", utility_type="STEAM", rate=Decimal("2450.0000"), currency="INR", uom="MT", effective_from=now_utc - timedelta(days=30), is_active=True))
    session.add(UtilityTariff(plant_code="BOKARO", utility_type="ELECTRICITY_CAPTIVE", rate=Decimal("4.8000"), currency="INR", uom="KWH", effective_from=now_utc - timedelta(days=30), is_active=True))
    session.add(UtilityTariff(plant_code="BOKARO", utility_type="WATER", rate=Decimal("18.0000"), currency="INR", uom="M3", effective_from=now_utc - timedelta(days=30), is_active=True))

    # Cost policy
    session.add(CostPolicyVersion(
        plant_code="BOKARO",
        version_number="CP-2026-v1.0",
        effective_from=now_utc - timedelta(days=30),
        include_freight=True,
        include_unloading=True,
        include_recoverable_gst=False,
        byproduct_credit_mode="SEPARATE_CONTRIBUTION",
        is_active=True
    ))

    session.commit()
    yield session
    session.close()

def test_full_receipt_to_cost_workflow(test_db):
    """
    Complete end-to-end integration test verifying the entire GrainPulse lifecycle:
    Weighbridge -> QC -> Stock Ledger -> Production Run -> Utilities -> Costing Engine
    """
    supplier = test_db.query(Supplier).first()
    grain = test_db.query(GrainType).first()
    silo = test_db.query(StorageLocation).first()
    product = test_db.query(Product).first()
    enzyme = test_db.query(InputItem).first()
    steam_mtr = test_db.query(UtilityMeter).filter(UtilityMeter.utility_type == "STEAM").first()
    power_mtr = test_db.query(UtilityMeter).filter(UtilityMeter.utility_type == "ELECTRICITY_CAPTIVE").first()
    water_mtr = test_db.query(UtilityMeter).filter(UtilityMeter.utility_type == "WATER").first()

    mock_user = User(username="rajesh_ph", email="ph@bsaipl.com", full_name="Rajesh Sharma", hashed_password="pw")

    # Step 1: Record Goods Receipt
    gross = Decimal("42180.0000")
    tare = Decimal("15120.0000")
    net_weight = calculate_net_weight(gross, tare)
    assert net_weight == Decimal("27060.0000")

    base_amt = Decimal("756000.00")
    freight = Decimal("18000.00")
    unloading = Decimal("2500.00")
    rec_gst = Decimal("136080.00") # Excluded from landed cost!

    landed_amt = calculate_landed_amount(base_amt, freight, unloading)
    assert landed_amt == Decimal("776500.00")

    receipt = GoodsReceipt(
        grn_number="GRN-2026-00042",
        plant_code="BOKARO",
        supplier_id=supplier.id,
        grain_type_id=grain.id,
        storage_location_id=silo.id,
        vehicle_number="JH09AB1234",
        weighbridge_ticket="WB-0000912",
        gross_weight_kg=gross,
        tare_weight_kg=tare,
        net_weight_kg=net_weight,
        accepted_weight_kg=Decimal("0.0000"),
        rejected_weight_kg=Decimal("0.0000"),
        receipt_date=datetime.now(timezone.utc),
        status="DRAFT",
        invoice_base_amount=base_amt,
        freight_amount=freight,
        unloading_amount=unloading,
        recoverable_gst_amount=rec_gst,
        eligible_landed_amount=landed_amt,
        landed_cost_per_kg=Decimal("0.0000")
    )
    test_db.add(receipt)
    test_db.commit()

    # Step 2: Submit Receipt for QC
    sample = QualitySample(
        sample_number="QC-SAMP-001",
        plant_code="BOKARO",
        sample_type="GRAIN_RECEIPT",
        receipt_id=receipt.id,
        sample_date=datetime.now(timezone.utc),
        status="PENDING"
    )
    test_db.add(sample)
    receipt.status = "QC_PENDING"
    test_db.commit()

    # Step 3: Record QC Decision -> ACCEPTED
    record_sample_decision(
        db=test_db,
        sample_id=sample.id,
        decision="ACCEPTED",
        user=mock_user,
        accepted_weight_kg=net_weight
    )
    test_db.refresh(receipt)
    assert receipt.status == "ACCEPTED"
    assert receipt.accepted_weight_kg == Decimal("27060.0000")
    assert receipt.landed_cost_per_kg == Decimal("28.6955")

    # Step 4: Post Receipt to Inventory
    mov = post_goods_receipt(test_db, receipt.id, silo.id, mock_user)
    assert receipt.status == "POSTED"
    bal = get_or_create_stock_balance(test_db, grain.id, silo.id)
    assert bal.available_quantity_kg == Decimal("27060.0000")
    assert bal.moving_weighted_average_cost == Decimal("28.6955")

    # Step 5: Issue Grain to Production Run (18,500 kg)
    run_date = date.today()
    run = ProductionRun(
        run_number="RUN-20261107-A-01",
        plant_code="BOKARO",
        production_date=run_date,
        shift_code="A",
        start_time=datetime.now(timezone.utc) - timedelta(hours=8),
        end_time=datetime.now(timezone.utc),
        product_id=product.id,
        process_area="Fermentation Line 1",
        status="DRAFT",
        supervisor_name="Vikram Yadav"
    )
    test_db.add(run)
    test_db.commit()

    issue_mov = issue_stock_to_production(
        db=test_db,
        grain_type_id=grain.id,
        location_id=silo.id,
        quantity_kg=Decimal("18500.0000"),
        run_id=run.id,
        lot_id=mov.lot_id,
        user=mock_user
    )
    # Remaining balance: 27,060 - 18,500 = 8,560 kg
    test_db.refresh(bal)
    assert bal.available_quantity_kg == Decimal("8560.0000")

    # Record grain input in run
    test_db.add(ProductionInput(
        run_id=run.id,
        input_type="GRAIN",
        grain_type_id=grain.id,
        lot_id=mov.lot_id,
        quantity=Decimal("18500.0000"),
        uom="KG",
        unit_cost=bal.moving_weighted_average_cost,
        total_cost=issue_mov.total_cost,
        source_movement_id=issue_mov.id
    ))

    # Record Enzyme input: 12.5 kg @ ₹185.00/kg = ₹2,312.50
    test_db.add(ProductionInput(
        run_id=run.id,
        input_type="ENZYME",
        item_id=enzyme.id,
        quantity=Decimal("12.5000"),
        uom="KG",
        unit_cost=Decimal("185.0000"),
        total_cost=Decimal("2312.50")
    ))

    # Step 6: Record Output: 24,500 L Standard Volume at 99.6% ABV
    saleable_kl, saleable_klaa = calculate_production_output_volumes(
        standard_volume_l=Decimal("24500.000"),
        saleable_standard_volume_l=Decimal("24400.000"),
        rejected_standard_volume_l=Decimal("100.000"),
        abv_percent=Decimal("99.6")
    )
    test_db.add(ProductionOutput(
        run_id=run.id,
        product_id=product.id,
        standard_volume_l=Decimal("24500.000"),
        saleable_standard_volume_l=Decimal("24400.000"),
        rejected_standard_volume_l=Decimal("100.000"),
        abv_percent=Decimal("99.6"),
        saleable_kl=saleable_kl,
        saleable_klaa=saleable_klaa,
        qc_status="ACCEPTED"
    ))

    # Step 7: Record By-product DDGS: 5,300 kg (held separate)
    test_db.add(DdgsRecord(
        run_id=run.id,
        quantity_kg=Decimal("5300.0000"),
        moisture_pct=Decimal("10.00"),
        saleable_stock_kg=Decimal("5300.0000")
    ))

    # Step 8: Record Utilities Readings
    # Steam: 58 MT @ ₹2,450/MT = ₹142,100.00
    test_db.add(UtilityReading(
        plant_code="BOKARO",
        meter_id=steam_mtr.id,
        production_run_id=run.id,
        reading_date=run_date,
        quantity=Decimal("58.0000"),
        uom="MT",
        tariff_rate=Decimal("2450.0000"),
        total_cost=Decimal("142100.00"),
        allocation_method="DIRECT_METER",
        status="APPROVED"
    ))
    # Electricity: 8,200 kWh @ ₹4.80/kWh = ₹39,360.00
    test_db.add(UtilityReading(
        plant_code="BOKARO",
        meter_id=power_mtr.id,
        production_run_id=run.id,
        reading_date=run_date,
        quantity=Decimal("8200.0000"),
        uom="KWH",
        tariff_rate=Decimal("4.8000"),
        total_cost=Decimal("39360.00"),
        allocation_method="DIRECT_METER",
        status="APPROVED"
    ))
    # Water: 185 m3 @ ₹18.00/m3 = ₹3,330.00
    test_db.add(UtilityReading(
        plant_code="BOKARO",
        meter_id=water_mtr.id,
        production_run_id=run.id,
        reading_date=run_date,
        quantity=Decimal("185.0000"),
        uom="M3",
        tariff_rate=Decimal("18.0000"),
        total_cost=Decimal("3330.00"),
        allocation_method="DIRECT_METER",
        status="APPROVED"
    ))

    run.status = "APPROVED"
    test_db.commit()

    # Step 9: Execute Costing Engine
    calc = execute_production_costing(test_db, run.id, mock_user)
    test_db.commit()

    # Total grain cost = 18,500 * 28.6955 = 530,866.75
    assert calc.grain_cost == Decimal("530866.75")
    assert calc.enzymes_cost == Decimal("2312.50")
    # Direct material cost = 530,866.75 + 2,312.50 = 533,179.25
    assert calc.direct_material_cost == Decimal("533179.25")

    # Utility cost = 142,100 + 39,360 + 3,330 = 184,790.00
    assert calc.steam_cost == Decimal("142100.00")
    assert calc.electricity_cost == Decimal("39360.00")
    assert calc.water_cost == Decimal("3330.00")
    assert calc.utility_cost == Decimal("184790.00")

    # Variable manufacturing cost = 533,179.25 + 184,790.00 = 717,969.25
    assert calc.variable_manufacturing_cost == Decimal("717969.25")

    # Saleable KL = 24.4000
    assert calc.saleable_kl == Decimal("24.4000")
    # Saleable KLAA = 24.4000 * 0.996 = 24.3024
    assert calc.saleable_klaa == Decimal("24.3024")

    # Cost per KL = 717,969.25 / 24.4000 = ₹29,424.97 / KL
    assert calc.cost_per_kl == Decimal("29424.97")

    # Cost per KLAA = 717,969.25 / 24.3024 = ₹29,543.14 / KLAA
    assert calc.cost_per_klaa == Decimal("29543.14")

    # Specific grain intensity: 18,500 kg / 24.4000 KL = 758.1967 kg/KL
    assert calc.grain_kg_per_kl == Decimal("758.1967")

    # Completeness status
    assert calc.completeness_status == "COMPLETE"
    assert calc.missing_inputs_reason is None

