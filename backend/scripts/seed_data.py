import os
import sys
import random
from datetime import datetime, timezone, timedelta, date
from decimal import Decimal

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.session import SessionLocal
from app.db.init_db import init_database
from app.db.models.plant import Plant
from app.db.models.user import User
from app.db.models.masters import Supplier, GrainType, Product, StorageLocation, InputItem, InputRate
from app.db.models.procurement import GoodsReceipt
from app.db.models.quality import QualitySample, QualityResult, QualitySpecification
from app.db.models.inventory import StockBalance, StockMovement, InventoryLot
from app.db.models.production import ProductionRun, ProductionInput, ProductionOutput, DdgsRecord
from app.db.models.utilities import UtilityMeter, UtilityReading
from app.db.models.costing import CostCalculation, CostPolicyVersion, PeriodLock

from app.modules.procurement.service import calculate_net_weight, calculate_landed_amount, calculate_landed_cost_per_kg
from app.modules.inventory.service import post_goods_receipt, issue_stock_to_production, get_or_create_stock_balance
from app.modules.production.service import calculate_production_output_volumes
from app.modules.costing.service import execute_production_costing

def generate_synthetic_data(days: int = 60):
    db = SessionLocal()
    try:
        init_database(db)
        print("Master data and tables initialized.")

        admin_user = db.query(User).filter(User.username == "admin").first()
        qc_user = db.query(User).filter(User.username == "qc").first()
        stores_user = db.query(User).filter(User.username == "stores").first()
        prod_user = db.query(User).filter(User.username == "production").first()
        finance_user = db.query(User).filter(User.username == "finance").first()

        # 1. Create realistic synthetic suppliers
        suppliers_info = [
            ("SUP-001", "Kisan Agro Commodities Pvt Ltd", "20AABCK1234F1Z5", "SAP-V1001", "Ranchi Road, Bokaro"),
            ("SUP-002", "Chotanagpur Grain Traders", "20AAECG5678D1Z2", "SAP-V1002", "Dhanbad Ganj, Jharkhand"),
            ("SUP-003", "Damodar Agri Logistics Ltd", "20AALCD9012E1Z8", "SAP-V1003", "Bermo Coalfields Road, Bokaro"),
            ("SUP-004", "Jharkhand Krishi Producer Co Ltd", "20AAFFJ3456B1Z3", "SAP-V1004", "Hazaribagh Agro Hub"),
            ("SUP-005", "Eastern Biofeed Resources", "20AAGFE7890C1Z9", "SAP-V1005", "Industrial Area Phase II, Bokaro"),
        ]

        suppliers = []
        for code, name, gstin, sap_code, addr in suppliers_info:
            sup = db.query(Supplier).filter(Supplier.code == code).first()
            if not sup:
                sup = Supplier(
                    code=code,
                    name=name,
                    category="GRAIN_SUPPLIER",
                    gstin=gstin,
                    sap_vendor_code=sap_code,
                    address=addr,
                    state="Jharkhand",
                    active=True,
                    plant_code="BOKARO"
                )
                db.add(sup)
                db.flush()
            suppliers.append(sup)
        db.commit()

        broken_rice = db.query(GrainType).filter(GrainType.code == "BROKEN_RICE").first()
        silo1 = db.query(StorageLocation).filter(StorageLocation.code == "WH-SILO-01").first()
        product = db.query(Product).filter(Product.code == "FUEL_ETHANOL").first()
        enzyme = db.query(InputItem).filter(InputItem.code == "ENZ-ALPHA").first()

        steam_meter = db.query(UtilityMeter).filter(UtilityMeter.meter_code == "MTR-STM-01").first()
        power_meter = db.query(UtilityMeter).filter(UtilityMeter.meter_code == "MTR-PWR-CAPTIVE").first()
        water_meter = db.query(UtilityMeter).filter(UtilityMeter.meter_code == "MTR-WTR-01").first()

        # Seed Opening balance if zero or low
        balance = get_or_create_stock_balance(db, broken_rice.id, silo1.id)
        if balance.available_quantity_kg < Decimal("1000000"):
            balance.available_quantity_kg = Decimal("2000000.0000") # 2,000 MT opening inventory
            balance.moving_weighted_average_cost = Decimal("26.5000")
            db.commit()

        start_date = date.today() - timedelta(days=days)
        print(f"Generating synthetic operational history from {start_date} to {date.today()}...")

        total_receipts = 0
        total_runs = 0

        random.seed(42)

        for d in range(days):
            current_date = start_date + timedelta(days=d)
            dt_base = datetime.combine(current_date, datetime.min.time()).replace(tzinfo=timezone.utc)

            # 1. Generate 2 to 4 Grain Receipts per day (approx 55 - 110 MT)
            num_receipts = random.randint(2, 4)
            for r_idx in range(num_receipts):
                total_receipts += 1
                sup = random.choice(suppliers)
                truck_num = f"JH09{random.choice(['AA','AB','AC','AD','BA','BB'])}{random.randint(1000, 9999)}"
                ticket_num = f"WB-{current_date.strftime('%y%m%d')}-{r_idx+1:02d}"

                gross = Decimal(str(random.randint(38000, 44000)))
                tare = Decimal(str(random.randint(13000, 16000)))
                net = gross - tare

                # Base price ₹25.50 to ₹27.80 per kg
                base_price_kg = Decimal(str(round(random.uniform(25.50, 27.80), 2)))
                base_amt = (net * base_price_kg).quantize(Decimal("0.01"))
                freight = Decimal(str(random.randint(14000, 22000)))
                unloading = Decimal(str(random.randint(1800, 3200)))
                rec_gst = (base_amt * Decimal("0.05")).quantize(Decimal("0.01"))

                landed_amt = calculate_landed_amount(base_amt, freight, unloading)
                grn_num = f"GRN-{current_date.strftime('%Y%m%d')}-{r_idx+1:02d}"

                receipt = GoodsReceipt(
                    grn_number=grn_num,
                    plant_code="BOKARO",
                    supplier_id=sup.id,
                    grain_type_id=broken_rice.id,
                    storage_location_id=silo1.id,
                    po_reference=f"PO-{current_date.strftime('%Y%m')}-{random.randint(100, 999)}",
                    vehicle_number=truck_num,
                    transporter="Bokaro Roadways Transport",
                    weighbridge_ticket=ticket_num,
                    gross_weight_kg=gross,
                    tare_weight_kg=tare,
                    net_weight_kg=net,
                    accepted_weight_kg=net,
                    rejected_weight_kg=Decimal("0"),
                    receipt_date=dt_base + timedelta(hours=random.randint(6, 16)),
                    status="ACCEPTED",
                    invoice_number=f"INV-{random.randint(10000, 99999)}",
                    invoice_date=dt_base,
                    invoice_base_amount=base_amt,
                    freight_amount=freight,
                    unloading_amount=unloading,
                    non_recoverable_tax_amount=Decimal("0.00"),
                    recoverable_gst_amount=rec_gst,
                    discount_amount=Decimal("0.00"),
                    eligible_landed_amount=landed_amt,
                    landed_cost_per_kg=calculate_landed_cost_per_kg(landed_amt, net),
                    source_type="MANUAL"
                )
                db.add(receipt)
                db.flush()

                # Add Quality Sample
                sample = QualitySample(
                    sample_number=f"QC-{receipt.grn_number}",
                    plant_code="BOKARO",
                    sample_type="GRAIN_RECEIPT",
                    receipt_id=receipt.id,
                    sample_date=receipt.receipt_date,
                    status="ACCEPTED",
                    decision_by="qc",
                    decision_at=receipt.receipt_date + timedelta(minutes=30)
                )
                db.add(sample)
                db.flush()

                # Add sample test results
                moisture_val = Decimal(str(round(random.uniform(12.0, 13.8), 2)))
                starch_val = Decimal(str(round(random.uniform(66.0, 69.5), 2)))
                db.add(QualityResult(sample_id=sample.id, parameter_code="MOISTURE", parameter_name="Moisture Content", numeric_value=moisture_val, uom="%", is_passed=True))
                db.add(QualityResult(sample_id=sample.id, parameter_code="STARCH_CONTENT", parameter_name="Starch Content", numeric_value=starch_val, uom="%", is_passed=True))

                # Post receipt to inventory
                post_goods_receipt(db, receipt.id, silo1.id, stores_user)

            # 2. Generate 1 or 2 Production Runs per day (Shift A & Shift B)
            for shift_code, start_hr, end_hr in [("A", 6, 14), ("B", 14, 22)]:
                total_runs += 1
                run_num = f"RUN-{current_date.strftime('%Y%m%d')}-{shift_code}"
                run = ProductionRun(
                    run_number=run_num,
                    plant_code="BOKARO",
                    production_date=current_date,
                    shift_code=shift_code,
                    start_time=dt_base + timedelta(hours=start_hr),
                    end_time=dt_base + timedelta(hours=end_hr),
                    product_id=product.id,
                    process_area="Distillery & Fermentation Unit",
                    status="APPROVED",
                    supervisor_name="Vikram Yadav",
                    approved_by="planthead",
                    approved_at=dt_base + timedelta(hours=end_hr + 1),
                    downtime_hours=Decimal(str(random.choice([0.0, 0.0, 0.5, 1.0])))
                )
                db.add(run)
                db.flush()

                # Issue 26,000 to 33,000 kg of grain
                issue_kg = Decimal(str(random.randint(26000, 33000)))
                issue_mov = issue_stock_to_production(
                    db=db,
                    grain_type_id=broken_rice.id,
                    location_id=silo1.id,
                    quantity_kg=issue_kg,
                    run_id=run.id,
                    lot_id=None,
                    user=prod_user
                )

                db.add(ProductionInput(
                    run_id=run.id,
                    input_type="GRAIN",
                    grain_type_id=broken_rice.id,
                    quantity=issue_kg,
                    uom="KG",
                    unit_cost=issue_mov.unit_cost,
                    total_cost=issue_mov.total_cost,
                    source_movement_id=issue_mov.id,
                    is_unallocated_lot=True
                ))

                # Enzyme input: 18 kg @ ₹185 = ₹3,330
                enz_qty = Decimal(str(random.randint(16, 22)))
                db.add(ProductionInput(
                    run_id=run.id,
                    input_type="ENZYME",
                    item_id=enzyme.id,
                    quantity=enz_qty,
                    uom="KG",
                    unit_cost=Decimal("185.0000"),
                    total_cost=(enz_qty * Decimal("185.0000")).quantize(Decimal("0.01"))
                ))

                # Output: Ethanol volume ~35,000 to 44,000 L
                std_vol = Decimal(str(random.randint(35000, 44000)))
                saleable_vol = std_vol - Decimal(str(random.randint(50, 150)))
                abv_val = Decimal(str(round(random.uniform(99.55, 99.65), 2)))

                s_kl, s_klaa = calculate_production_output_volumes(
                    standard_volume_l=std_vol,
                    saleable_standard_volume_l=saleable_vol,
                    rejected_standard_volume_l=std_vol - saleable_vol,
                    abv_percent=abv_val
                )

                db.add(ProductionOutput(
                    run_id=run.id,
                    product_id=product.id,
                    standard_volume_l=std_vol,
                    saleable_standard_volume_l=saleable_vol,
                    rejected_standard_volume_l=std_vol - saleable_vol,
                    abv_percent=abv_val,
                    saleable_kl=s_kl,
                    saleable_klaa=s_klaa,
                    qc_status="ACCEPTED"
                ))

                # DDGS output: ~8,000 kg
                db.add(DdgsRecord(
                    run_id=run.id,
                    quantity_kg=Decimal(str(random.randint(7500, 9500))),
                    moisture_pct=Decimal("10.00"),
                    saleable_stock_kg=Decimal(str(random.randint(7500, 9500)))
                ))

                # Utilities: Steam (80 - 100 MT), Power (12,000 - 16,000 kWh), Water (250 - 320 m3)
                steam_qty = Decimal(str(random.randint(80, 100)))
                db.add(UtilityReading(
                    plant_code="BOKARO",
                    meter_id=steam_meter.id,
                    production_run_id=run.id,
                    reading_date=current_date,
                    quantity=steam_qty,
                    uom="MT",
                    tariff_rate=Decimal("2450.0000"),
                    total_cost=(steam_qty * Decimal("2450.0000")).quantize(Decimal("0.01")),
                    allocation_method="DIRECT_METER",
                    status="APPROVED"
                ))

                pwr_qty = Decimal(str(random.randint(12000, 16000)))
                db.add(UtilityReading(
                    plant_code="BOKARO",
                    meter_id=power_meter.id,
                    production_run_id=run.id,
                    reading_date=current_date,
                    quantity=pwr_qty,
                    uom="KWH",
                    tariff_rate=Decimal("4.8000"),
                    total_cost=(pwr_qty * Decimal("4.8000")).quantize(Decimal("0.01")),
                    allocation_method="DIRECT_METER",
                    status="APPROVED"
                ))

                wtr_qty = Decimal(str(random.randint(250, 320)))
                db.add(UtilityReading(
                    plant_code="BOKARO",
                    meter_id=water_meter.id,
                    production_run_id=run.id,
                    reading_date=current_date,
                    quantity=wtr_qty,
                    uom="M3",
                    tariff_rate=Decimal("18.0000"),
                    total_cost=(wtr_qty * Decimal("18.0000")).quantize(Decimal("0.01")),
                    allocation_method="DIRECT_METER",
                    status="APPROVED"
                ))

                db.commit()

                # Execute costing engine
                execute_production_costing(db, run.id, finance_user)
                db.commit()

        # 3. Create Period Lock for the previous completed month
        prev_month_end = date.today().replace(day=1) - timedelta(days=1)
        prev_month_start = prev_month_end.replace(day=1)
        lock_name = f"{prev_month_start.strftime('%B %Y')} Financial Close"

        existing_lock = db.query(PeriodLock).filter(PeriodLock.period_name == lock_name).first()
        if not existing_lock:
            db.add(PeriodLock(
                plant_code="BOKARO",
                period_start=prev_month_start,
                period_end=prev_month_end,
                period_name=lock_name,
                status="LOCKED",
                locked_by="finance@bsaipl.com",
                locked_at=datetime.now(timezone.utc)
            ))
            db.commit()

        print(f"Successfully generated {total_receipts} goods receipts and {total_runs} production runs over {days} operational days.")

    finally:
        db.close()

if __name__ == "__main__":
    generate_synthetic_data(days=60)
