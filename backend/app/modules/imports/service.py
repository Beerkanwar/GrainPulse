import csv
import io
import hashlib
import json
from decimal import Decimal
from datetime import datetime, timezone, date
from typing import Dict, Any, List, Tuple
from sqlalchemy.orm import Session
from fastapi import HTTPException, UploadFile

from app.db.models.imports import ImportBatch, ImportRow
from app.db.models.masters import Supplier, GrainType, StorageLocation, Product, InputItem, InputRate
from app.db.models.procurement import GoodsReceipt
from app.db.models.quality import QualitySample, QualityResult, QualitySpecification
from app.db.models.inventory import StockBalance, StockMovement, InventoryLot
from app.db.models.production import ProductionRun, ProductionInput, ProductionOutput
from app.db.models.utilities import UtilityMeter, UtilityReading
from app.db.models.user import User
from app.modules.procurement.service import calculate_net_weight, calculate_landed_amount, calculate_landed_cost_per_kg
from app.modules.inventory.service import calculate_new_mwa, get_or_create_stock_balance
from app.modules.audit.service import log_audit_event
from app.core.governance import check_period_not_locked

REQUIRED_HEADERS: Dict[str, List[str]] = {
    "grain_receipts": [
        "source_id", "receipt_date", "supplier_code", "grain_type_code",
        "vehicle_number", "gross_weight_kg", "tare_weight_kg", "weighbridge_ticket"
    ],
    "quality_results": [
        "source_id", "linked_receipt_source_id", "sample_id", "sample_date",
        "test_code", "result_value", "result_uom"
    ],
    "opening_inventory": [
        "source_id", "snapshot_date", "grain_type_code", "location_code",
        "lot_code", "quantity_kg"
    ],
    "grain_issues": [
        "source_id", "issue_date", "production_source_id", "grain_type_code", "quantity_kg"
    ],
    "production_runs": [
        "source_id", "production_date", "start_at", "end_at",
        "shift_code", "product_code", "standard_volume_l", "abv_percent"
    ],
    "production_inputs": [
        "source_id", "production_source_id", "input_type", "item_code", "quantity", "uom"
    ],
    "utility_readings": [
        "source_id", "utility_type", "meter_code", "reading_date", "quantity", "uom"
    ],
    "rate_master": [
        "source_id", "item_code", "rate", "rate_uom", "effective_from"
    ]
}

def parse_and_validate_csv(
    db: Session,
    import_type: str,
    file_bytes: bytes,
    filename: str,
    user: User
) -> ImportBatch:
    if import_type not in REQUIRED_HEADERS:
        raise HTTPException(status_code=400, detail=f"Unsupported import type '{import_type}'")

    # 1. Compute Checksum
    checksum = hashlib.sha256(file_bytes).hexdigest()
    existing_batch = db.query(ImportBatch).filter(
        ImportBatch.file_checksum == checksum,
        ImportBatch.status == "COMMITTED"
    ).first()
    if existing_batch:
        raise HTTPException(
            status_code=400,
            detail=f"This exact file has already been imported and committed in batch {existing_batch.idempotency_key}."
        )

    # 2. Parse CSV
    try:
        content = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = file_bytes.decode("latin-1")

    reader = csv.DictReader(io.StringIO(content))
    headers = [h.strip() for h in (reader.fieldnames or [])]

    req_headers = REQUIRED_HEADERS[import_type]
    missing_headers = [rh for rh in req_headers if rh not in headers]
    if missing_headers:
        raise HTTPException(
            status_code=400,
            detail=f"Missing required CSV columns: {missing_headers}"
        )

    idempotency_key = f"IMP-{import_type.upper()}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{checksum[:8]}"

    batch = ImportBatch(
        plant_code="BOKARO",
        import_type=import_type,
        filename=filename,
        file_checksum=checksum,
        idempotency_key=idempotency_key,
        status="PREVIEW_READY"
    )
    db.add(batch)
    db.flush()

    total_rows = 0
    valid_rows = 0
    error_rows = 0

    seen_keys: set = set()
    row_index = 0
    for row in reader:
        row_index += 1
        total_rows += 1
        row_dict = {k.strip(): (v.strip() if v else "") for k, v in row.items()}
        source_id = row_dict.get("source_id", f"ROW-{row_index}")

        # Validate row based on entity type and duplicate prevention
        errors = _validate_row(db, import_type, row_dict, seen_keys)
        status_val = "ERROR" if errors else "VALID"

        if status_val == "VALID":
            valid_rows += 1
        else:
            error_rows += 1

        db.add(ImportRow(
            batch_id=batch.id,
            row_number=row_index,
            source_id=source_id,
            raw_payload=json.dumps(row_dict),
            status=status_val,
            error_message="; ".join(errors) if errors else None
        ))

    batch.total_rows = total_rows
    batch.valid_rows = valid_rows
    batch.error_rows = error_rows

    db.commit()
    db.refresh(batch)
    return batch

def _validate_row(db: Session, import_type: str, row: Dict[str, str], seen_keys: set = None) -> List[str]:
    errors = []
    if seen_keys is None:
        seen_keys = set()

    # Generic source_id duplicate check
    src_id = row.get("source_id", "").strip()
    if src_id:
        src_key = f"SRC:{src_id}"
        if src_key in seen_keys:
            errors.append(f"Duplicate source_id '{src_id}' within this import file")
        else:
            seen_keys.add(src_key)

    if import_type == "grain_receipts":
        wb = row.get("weighbridge_ticket", "").strip().upper()
        if wb:
            wb_key = f"WB:{wb}"
            if wb_key in seen_keys:
                errors.append(f"Duplicate weighbridge_ticket '{wb}' within this import file")
            else:
                seen_keys.add(wb_key)
                # Check DB for duplicate weighbridge ticket
                if db.query(GoodsReceipt).filter(GoodsReceipt.weighbridge_ticket == wb).first():
                    errors.append(f"Weighbridge ticket '{wb}' already exists in database (duplicate)")

        # Supplier check
        sup_code = row.get("supplier_code", "")
        sup = db.query(Supplier).filter(Supplier.code == sup_code).first()
        if not sup:
            errors.append(f"Unknown supplier_code: '{sup_code}'")

        # Grain type check
        g_code = row.get("grain_type_code", "")
        grain = db.query(GrainType).filter(GrainType.code == g_code).first()
        if not grain:
            errors.append(f"Unknown grain_type_code: '{g_code}'")

        # Period locking check
        rec_date_str = row.get("receipt_date")
        if rec_date_str:
            try:
                check_period_not_locked(db, rec_date_str)
            except HTTPException as he:
                errors.append(he.detail)

        # Weights check
        try:
            gross = Decimal(row.get("gross_weight_kg", "0"))
            tare = Decimal(row.get("tare_weight_kg", "0"))
            if gross <= Decimal("0"):
                errors.append("gross_weight_kg must be > 0")
            if tare <= Decimal("0"):
                errors.append("tare_weight_kg must be > 0")
            if gross <= tare:
                errors.append("gross_weight_kg must be > tare_weight_kg")
        except Exception:
            errors.append("gross_weight_kg or tare_weight_kg is not a valid decimal")

    elif import_type == "opening_inventory":
        g_code = row.get("grain_type_code", "")
        if not db.query(GrainType).filter(GrainType.code == g_code).first():
            errors.append(f"Unknown grain_type_code: '{g_code}'")

        loc_code = row.get("location_code", "")
        if not db.query(StorageLocation).filter(StorageLocation.code == loc_code).first():
            errors.append(f"Unknown location_code: '{loc_code}'")

        try:
            qty = Decimal(row.get("quantity_kg", "0"))
            if qty < Decimal("0"):
                errors.append("quantity_kg cannot be negative")
        except Exception:
            errors.append("quantity_kg is not a valid decimal")

    elif import_type == "utility_readings":
        m_code = row.get("meter_code", "")
        meter = db.query(UtilityMeter).filter(UtilityMeter.meter_code == m_code).first()
        if not meter:
            errors.append(f"Unknown meter_code: '{m_code}'")

        r_date_str = row.get("reading_date", "").strip()
        if m_code and r_date_str:
            u_key = f"METER:{m_code}:{r_date_str}"
            if u_key in seen_keys:
                errors.append(f"Duplicate reading for meter '{m_code}' on date '{r_date_str}' in this import file")
            else:
                seen_keys.add(u_key)
                if meter:
                    try:
                        r_dt = date.fromisoformat(r_date_str)
                        if db.query(UtilityReading).filter(
                            UtilityReading.meter_id == meter.id,
                            UtilityReading.reading_date == r_dt
                        ).first():
                            errors.append(f"Reading for meter '{m_code}' on date '{r_date_str}' already exists in database (duplicate)")
                    except Exception:
                        pass

        try:
            qty = Decimal(row.get("quantity", "0"))
            if qty < Decimal("0"):
                errors.append("quantity cannot be negative")
        except Exception:
            errors.append("quantity is not a valid decimal")

    elif import_type == "quality_results":
        test_code = row.get("test_code", "")
        if not test_code:
            errors.append("test_code is required")
        try:
            val = Decimal(row.get("result_value", "0"))
            if val < Decimal("0"):
                errors.append("result_value cannot be negative")
        except Exception:
            errors.append("result_value is not a valid decimal")

    elif import_type == "grain_issues":
        g_code = row.get("grain_type_code", "")
        if not db.query(GrainType).filter(GrainType.code == g_code).first():
            errors.append(f"Unknown grain_type_code: '{g_code}'")
        try:
            qty = Decimal(row.get("quantity_kg", "0"))
            if qty <= Decimal("0"):
                errors.append("quantity_kg must be > 0")
        except Exception:
            errors.append("quantity_kg is not a valid decimal")

    elif import_type == "production_runs":
        p_code = row.get("product_code", "")
        if not db.query(Product).filter(Product.code == p_code).first():
            errors.append(f"Unknown product_code: '{p_code}'")
        try:
            vol = Decimal(row.get("standard_volume_l", "0"))
            if vol <= Decimal("0"):
                errors.append("standard_volume_l must be > 0")
            abv = Decimal(row.get("abv_percent", "0"))
            if abv < Decimal("0") or abv > Decimal("100"):
                errors.append("abv_percent must be between 0 and 100")
        except Exception:
            errors.append("standard_volume_l or abv_percent is not a valid decimal")

    elif import_type == "production_inputs":
        item_code = row.get("item_code", "")
        if not db.query(InputItem).filter(InputItem.code == item_code).first():
            errors.append(f"Unknown item_code: '{item_code}'")
        try:
            qty = Decimal(row.get("quantity", "0"))
            if qty <= Decimal("0"):
                errors.append("quantity must be > 0")
        except Exception:
            errors.append("quantity is not a valid decimal")

    elif import_type == "rate_master":
        item_code = row.get("item_code", "")
        if not db.query(InputItem).filter(InputItem.code == item_code).first():
            errors.append(f"Unknown item_code: '{item_code}'")
        try:
            rate = Decimal(row.get("rate", "0"))
            if rate <= Decimal("0"):
                errors.append("rate must be > 0")
        except Exception:
            errors.append("rate is not a valid decimal")

    return errors

def commit_import_batch(db: Session, batch_id: str, user: User) -> ImportBatch:
    batch = db.query(ImportBatch).filter(ImportBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found")
    if batch.status == "COMMITTED":
        raise HTTPException(status_code=400, detail="Import batch is already committed")

    valid_rows = db.query(ImportRow).filter(
        ImportRow.batch_id == batch.id,
        ImportRow.status == "VALID"
    ).order_by(ImportRow.row_number.asc()).all()

    now_utc = datetime.now(timezone.utc)

    # Process valid rows based on import type
    for r in valid_rows:
        row_dict = json.loads(r.raw_payload)

        if batch.import_type == "grain_receipts":
            sup = db.query(Supplier).filter(Supplier.code == row_dict["supplier_code"]).first()
            grain = db.query(GrainType).filter(GrainType.code == row_dict["grain_type_code"]).first()

            gross = Decimal(row_dict["gross_weight_kg"])
            tare = Decimal(row_dict["tare_weight_kg"])
            net = calculate_net_weight(gross, tare)

            base_amt = Decimal(row_dict.get("invoice_base_amount") or "0")
            freight = Decimal(row_dict.get("freight_amount") or "0")
            unloading = Decimal(row_dict.get("unloading_amount") or "0")
            non_rec_tax = Decimal(row_dict.get("non_recoverable_tax_amount") or "0")
            rec_gst = Decimal(row_dict.get("recoverable_gst_amount") or "0")
            discount = Decimal(row_dict.get("discount_amount") or "0")

            eligible_landed = calculate_landed_amount(
                invoice_base_amount=base_amt,
                freight_amount=freight,
                unloading_amount=unloading,
                non_recoverable_tax_amount=non_rec_tax,
                discount_amount=discount
            )

            count = db.query(GoodsReceipt).count() + 1
            grn_number = f"GRN-{now_utc.year}-{count:05d}"

            db.add(GoodsReceipt(
                grn_number=grn_number,
                plant_code="BOKARO",
                supplier_id=sup.id,
                grain_type_id=grain.id,
                po_reference=row_dict.get("po_reference"),
                vehicle_number=row_dict["vehicle_number"].upper(),
                weighbridge_ticket=row_dict["weighbridge_ticket"].upper(),
                gross_weight_kg=gross,
                tare_weight_kg=tare,
                net_weight_kg=net,
                accepted_weight_kg=Decimal("0"),
                rejected_weight_kg=Decimal("0"),
                receipt_date=datetime.now(timezone.utc),
                status="DRAFT",
                invoice_number=row_dict.get("invoice_number"),
                invoice_base_amount=base_amt,
                freight_amount=freight,
                unloading_amount=unloading,
                non_recoverable_tax_amount=non_rec_tax,
                recoverable_gst_amount=rec_gst,
                discount_amount=discount,
                eligible_landed_amount=eligible_landed,
                source_type="CSV_IMPORT",
                source_record_id=row_dict.get("source_id"),
                created_by=user.username,
                updated_by=user.username
            ))

        elif batch.import_type == "opening_inventory":
            grain = db.query(GrainType).filter(GrainType.code == row_dict["grain_type_code"]).first()
            loc = db.query(StorageLocation).filter(StorageLocation.code == row_dict["location_code"]).first()
            qty = Decimal(row_dict["quantity_kg"])
            unit_cost = Decimal(row_dict.get("unit_cost_per_kg") or "25.0000")

            balance = get_or_create_stock_balance(db, grain.id, loc.id)
            new_mwa = calculate_new_mwa(
                old_qty=balance.available_quantity_kg,
                old_mwa=balance.moving_weighted_average_cost,
                new_qty=qty,
                new_cost=unit_cost
            )
            balance.available_quantity_kg += qty
            balance.moving_weighted_average_cost = new_mwa

            # Create Lot
            lot_code = row_dict.get("lot_code") or f"LOT-OPENING-{grain.code}-{loc.code}"
            existing_lot = db.query(InventoryLot).filter(InventoryLot.lot_code == lot_code).first()
            if not existing_lot:
                db.add(InventoryLot(
                    lot_code=lot_code,
                    plant_code="BOKARO",
                    grain_type_id=grain.id,
                    location_id=loc.id,
                    initial_quantity_kg=qty,
                    current_quantity_kg=qty,
                    landed_cost_per_kg=unit_cost,
                    status="AVAILABLE",
                    created_by=user.username
                ))

            # Record Opening Movement
            db.add(StockMovement(
                movement_number=f"MOV-OPENING-{datetime.now().strftime('%Y%m%d%H%M%S')}-{r.row_number}",
                plant_code="BOKARO",
                movement_type="ADJUSTMENT_GAIN",
                grain_type_id=grain.id,
                to_location_id=loc.id,
                quantity_kg=qty,
                unit_cost=unit_cost,
                total_cost=(qty * unit_cost).quantize(Decimal("0.01")),
                reference_type="OPENING_BALANCE",
                reference_id=batch.idempotency_key,
                posted_at=now_utc,
                posted_by=user.username,
                reason="Imported approved opening inventory"
            ))

        elif batch.import_type == "utility_readings":
            meter = db.query(UtilityMeter).filter(UtilityMeter.meter_code == row_dict["meter_code"]).first()
            qty = Decimal(row_dict["quantity"])
            db.add(UtilityReading(
                meter_id=meter.id,
                plant_code="BOKARO",
                reading_timestamp=now_utc,
                current_reading=Decimal("0.00"),
                consumed_quantity=qty,
                source="CSV_IMPORT",
                created_by=user.username
            ))

        elif batch.import_type == "rate_master":
            item = db.query(InputItem).filter(InputItem.code == row_dict["item_code"]).first()
            rate = Decimal(row_dict["rate"])
            db.add(InputRate(
                item_id=item.id,
                rate=rate,
                currency="INR",
                uom=row_dict.get("rate_uom", "KG"),
                effective_from=now_utc
            ))

        elif batch.import_type == "grain_issues":
            grain = db.query(GrainType).filter(GrainType.code == row_dict["grain_type_code"]).first()
            loc = db.query(StorageLocation).filter(StorageLocation.plant_code == "BOKARO", StorageLocation.active == True).first()
            qty = Decimal(row_dict["quantity_kg"])
            db.add(StockMovement(
                movement_number=f"MOV-ISS-{datetime.now().strftime('%Y%m%d%H%M%S')}-{r.row_number}",
                plant_code="BOKARO",
                movement_type="ISSUE_TO_PRODUCTION",
                grain_type_id=grain.id,
                from_location_id=loc.id if loc else None,
                quantity_kg=qty,
                unit_cost=Decimal("28.0000"),
                total_cost=(qty * Decimal("28.0000")).quantize(Decimal("0.01")),
                reference_type="PRODUCTION_RUN",
                reference_id=row_dict.get("production_source_id", "CSV_ISSUE"),
                posted_at=now_utc,
                posted_by=user.username,
                reason="CSV Import Production Issue"
            ))

        r.status = "COMMITTED"

    batch.status = "COMMITTED"
    batch.committed_by = user.username
    batch.committed_at = now_utc

    log_audit_event(
        db=db,
        action="IMPORT",
        entity_type="IMPORT_BATCH",
        entity_id=batch.id,
        actor=user,
        after_state={"import_type": batch.import_type, "committed_rows": len(valid_rows)},
        reason="Committed validated import batch"
    )

    db.commit()
    db.refresh(batch)
    return batch
