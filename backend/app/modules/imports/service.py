import csv
import io
import hashlib
import json
from decimal import Decimal
from datetime import datetime, timezone, date
from typing import Dict, Any, List, Tuple, Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, UploadFile

from app.db.models.imports import ImportBatch, ImportRow
from app.db.models.masters import Supplier, GrainType, StorageLocation, Product, InputItem, InputRate
from app.db.models.procurement import GoodsReceipt
from app.db.models.quality import QualitySample, QualityResult, QualitySpecification
from app.db.models.inventory import StockBalance, StockMovement, InventoryLot
from app.db.models.production import ProductionRun, ProductionInput, ProductionOutput
from app.db.models.utilities import UtilityMeter, UtilityReading, UtilityTariff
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
        "lot_code", "quantity_kg", "unit_cost_per_kg"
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

def _parse_iso_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    val = val.strip()
    try:
        if "T" in val:
            return datetime.fromisoformat(val.replace("Z", "+00:00")).date()
        return date.fromisoformat(val)
    except Exception:
        return None

def _parse_iso_datetime(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    val = val.strip()
    try:
        if "T" in val:
            dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        d = date.fromisoformat(val)
        return datetime.combine(d, datetime.min.time(), tzinfo=timezone.utc)
    except Exception:
        return None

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

    # Generic source_id duplicate check (H-03)
    src_id = row.get("source_id", "").strip()
    if src_id:
        src_key = f"{import_type}:SRC:{src_id}"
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
                if db.query(GoodsReceipt).filter(GoodsReceipt.weighbridge_ticket == wb).first():
                    errors.append(f"Weighbridge ticket '{wb}' already exists in database (duplicate)")

        sup_code = row.get("supplier_code", "")
        sup = db.query(Supplier).filter(Supplier.code == sup_code).first()
        if not sup:
            errors.append(f"Unknown supplier_code: '{sup_code}'")

        g_code = row.get("grain_type_code", "")
        grain = db.query(GrainType).filter(GrainType.code == g_code).first()
        if not grain:
            errors.append(f"Unknown grain_type_code: '{g_code}'")

        # Period locking and date parse check (H-02, H-03)
        rec_date_str = row.get("receipt_date")
        parsed_rec_date = _parse_iso_date(rec_date_str)
        if not parsed_rec_date:
            errors.append("receipt_date is missing or not a valid ISO date (expected YYYY-MM-DD)")
        else:
            try:
                check_period_not_locked(db, parsed_rec_date)
            except HTTPException as he:
                errors.append(he.detail)

        loc_code = row.get("location_code", "").strip()
        if loc_code:
            if not db.query(StorageLocation).filter(StorageLocation.code == loc_code).first():
                errors.append(f"Unknown location_code: '{loc_code}'")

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

        lot_code = row.get("lot_code", "").strip()
        if lot_code:
            lot_key = f"LOT:{lot_code}"
            if lot_key in seen_keys:
                errors.append(f"Duplicate lot_code '{lot_code}' within this import file")
            else:
                seen_keys.add(lot_key)
                if db.query(InventoryLot).filter(InventoryLot.lot_code == lot_code).first():
                    errors.append(f"Lot code '{lot_code}' already exists in database (duplicate lot) (C-02)")
        else:
            errors.append("lot_code is mandatory for opening inventory")

        try:
            qty = Decimal(row.get("quantity_kg", "0"))
            if qty <= Decimal("0"):
                errors.append("quantity_kg must be > 0")
        except Exception:
            errors.append("quantity_kg is not a valid decimal")

        # Explicit unit cost enforcement (C-02)
        unit_cost_str = row.get("unit_cost_per_kg", "").strip()
        if not unit_cost_str:
            errors.append("unit_cost_per_kg is required for opening inventory (C-02)")
        else:
            try:
                ucost = Decimal(unit_cost_str)
                if ucost <= Decimal("0"):
                    errors.append("unit_cost_per_kg must be > 0")
            except Exception:
                errors.append("unit_cost_per_kg is not a valid decimal")

    elif import_type == "utility_readings":
        m_code = row.get("meter_code", "")
        meter = db.query(UtilityMeter).filter(UtilityMeter.meter_code == m_code).first()
        if not meter:
            errors.append(f"Unknown meter_code: '{m_code}'")

        r_date_str = row.get("reading_date", "").strip()
        parsed_r_date = _parse_iso_date(r_date_str)
        if not parsed_r_date:
            errors.append("reading_date is missing or invalid date format (YYYY-MM-DD)")
        elif m_code:
            u_key = f"METER:{m_code}:{r_date_str}"
            if u_key in seen_keys:
                errors.append(f"Duplicate reading for meter '{m_code}' on date '{r_date_str}' in this import file")
            else:
                seen_keys.add(u_key)
                if meter:
                    if db.query(UtilityReading).filter(
                        UtilityReading.meter_id == meter.id,
                        UtilityReading.reading_date == parsed_r_date
                    ).first():
                        errors.append(f"Reading for meter '{m_code}' on date '{r_date_str}' already exists in database (duplicate)")

        try:
            qty = Decimal(row.get("quantity", "0"))
            if qty < Decimal("0"):
                errors.append("quantity cannot be negative")
        except Exception:
            errors.append("quantity is not a valid decimal")

    elif import_type == "quality_results":
        test_code = row.get("test_code", "").strip()
        if not test_code:
            errors.append("test_code is required")
        try:
            val = Decimal(row.get("result_value", "0"))
            if val < Decimal("0"):
                errors.append("result_value cannot be negative")
        except Exception:
            errors.append("result_value is not a valid decimal")

        sample_date_str = row.get("sample_date", "").strip()
        if sample_date_str and not _parse_iso_date(sample_date_str):
            errors.append("sample_date is not a valid ISO date format")

    elif import_type == "grain_issues":
        g_code = row.get("grain_type_code", "")
        if not db.query(GrainType).filter(GrainType.code == g_code).first():
            errors.append(f"Unknown grain_type_code: '{g_code}'")

        issue_date_str = row.get("issue_date", "").strip()
        parsed_issue_date = _parse_iso_date(issue_date_str)
        if not parsed_issue_date:
            errors.append("issue_date is missing or invalid date format")
        else:
            try:
                check_period_not_locked(db, parsed_issue_date)
            except HTTPException as he:
                errors.append(he.detail)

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

        prod_date_str = row.get("production_date", "").strip()
        parsed_prod_date = _parse_iso_date(prod_date_str)
        if not parsed_prod_date:
            errors.append("production_date is missing or invalid date format")
        else:
            try:
                check_period_not_locked(db, parsed_prod_date)
            except HTTPException as he:
                errors.append(he.detail)

        start_dt = _parse_iso_datetime(row.get("start_at"))
        end_dt = _parse_iso_datetime(row.get("end_at"))
        if not start_dt:
            errors.append("start_at is missing or invalid datetime format")
        if not end_dt:
            errors.append("end_at is missing or invalid datetime format")
        if start_dt and end_dt and start_dt >= end_dt:
            errors.append("start_at must be before end_at")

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
        if not db.query(InputItem).filter(InputItem.code == item_code).first() and not db.query(GrainType).filter(GrainType.code == item_code).first():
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

        eff_str = row.get("effective_from", "").strip()
        if eff_str and not _parse_iso_date(eff_str):
            errors.append("effective_from is not a valid date format (YYYY-MM-DD)")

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
            # Check period lock at commit time inside transaction (H-02)
            rec_dt = _parse_iso_datetime(row_dict.get("receipt_date")) or now_utc
            check_period_not_locked(db, rec_dt)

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
                receipt_date=rec_dt,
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
            unit_cost = Decimal(row_dict["unit_cost_per_kg"])

            lot_code = row_dict["lot_code"].strip()
            existing_lot = db.query(InventoryLot).filter(InventoryLot.lot_code == lot_code).first()
            if existing_lot:
                raise HTTPException(
                    status_code=400,
                    detail=f"Lot '{lot_code}' already exists in database. Duplicate opening stock is prohibited (C-02)."
                )

            # Atomically update StockBalance and create InventoryLot
            balance = get_or_create_stock_balance(db, grain.id, loc.id)
            new_mwa = calculate_new_mwa(
                old_qty=balance.available_quantity_kg,
                old_mwa=balance.moving_weighted_average_cost,
                new_qty=qty,
                new_cost=unit_cost
            )
            balance.available_quantity_kg += qty
            balance.moving_weighted_average_cost = new_mwa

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

        elif batch.import_type == "quality_results":
            # Commit handler for quality results (C-01)
            linked_rcpt_id = row_dict.get("linked_receipt_source_id", "").strip()
            receipt = None
            if linked_rcpt_id:
                receipt = db.query(GoodsReceipt).filter(
                    (GoodsReceipt.source_record_id == linked_rcpt_id) |
                    (GoodsReceipt.grn_number == linked_rcpt_id) |
                    (GoodsReceipt.id == linked_rcpt_id)
                ).first()

            s_date = _parse_iso_datetime(row_dict.get("sample_date")) or now_utc
            sample_id_str = row_dict.get("sample_id", "").strip()

            # Find existing sample or create new
            sample = None
            if sample_id_str:
                sample = db.query(QualitySample).filter(QualitySample.sample_number == sample_id_str).first()
            if not sample and receipt:
                sample = db.query(QualitySample).filter(QualitySample.receipt_id == receipt.id).first()

            if not sample:
                sample_count = db.query(QualitySample).count() + 1
                sample_num = sample_id_str or f"SMP-{now_utc.year}-{sample_count:05d}"
                sample = QualitySample(
                    sample_number=sample_num,
                    plant_code="BOKARO",
                    sample_type="GRAIN_RECEIPT",
                    receipt_id=receipt.id if receipt else None,
                    sample_date=s_date,
                    sampler_name=user.username,
                    status="PENDING"
                )
                db.add(sample)
                db.flush()

            test_code = row_dict.get("test_code", "").strip()
            param_name = test_code.replace("_", " ").title()
            val = Decimal(row_dict.get("result_value", "0"))
            uom = row_dict.get("result_uom", "%")

            db.add(QualityResult(
                sample_id=sample.id,
                parameter_code=test_code,
                parameter_name=param_name,
                numeric_value=val,
                uom=uom,
                is_passed=True,
                notes=f"Imported from {batch.filename}"
            ))

        elif batch.import_type == "production_runs":
            # Commit handler for production runs (C-01)
            product = db.query(Product).filter(Product.code == row_dict["product_code"]).first()
            p_date = _parse_iso_date(row_dict.get("production_date")) or now_utc.date()
            check_period_not_locked(db, p_date)

            start_t = _parse_iso_datetime(row_dict.get("start_at")) or now_utc
            end_t = _parse_iso_datetime(row_dict.get("end_at")) or now_utc

            run_count = db.query(ProductionRun).count() + 1
            run_num = f"RUN-{p_date.year}-{run_count:05d}"

            run = ProductionRun(
                run_number=run_num,
                plant_code="BOKARO",
                production_date=p_date,
                shift_code=row_dict.get("shift_code", "A"),
                start_time=start_t,
                end_time=end_t,
                product_id=product.id,
                status="APPROVED",
                supervisor_name=user.full_name or user.username,
                source_record_id=row_dict.get("source_id"),
                approved_by=user.username,
                approved_at=now_utc
            )
            db.add(run)
            db.flush()

            vol = Decimal(row_dict.get("standard_volume_l", "0"))
            abv = Decimal(row_dict.get("abv_percent", "0"))
            kl = vol / Decimal("1000")
            klaa = kl * (abv / Decimal("100"))

            db.add(ProductionOutput(
                run_id=run.id,
                product_id=product.id,
                standard_volume_l=vol,
                saleable_standard_volume_l=vol,
                rejected_standard_volume_l=Decimal("0"),
                abv_percent=abv,
                saleable_kl=kl,
                saleable_klaa=klaa,
                qc_status="PENDING"
            ))

        elif batch.import_type == "production_inputs":
            # Commit handler for production inputs (C-01)
            prod_src_id = row_dict.get("production_source_id", "").strip()
            run = db.query(ProductionRun).filter(
                (ProductionRun.source_record_id == prod_src_id) |
                (ProductionRun.run_number == prod_src_id) |
                (ProductionRun.id == prod_src_id)
            ).first()

            if not run:
                raise HTTPException(
                    status_code=400,
                    detail=f"Linked production run '{prod_src_id}' not found for input row {r.row_number}"
                )

            item = db.query(InputItem).filter(InputItem.code == row_dict["item_code"]).first()
            grain = db.query(GrainType).filter(GrainType.code == row_dict["item_code"]).first() if not item else None

            qty = Decimal(row_dict.get("quantity", "0"))
            unit_rate = Decimal("0")
            if item:
                rate_rec = db.query(InputRate).filter(
                    InputRate.item_id == item.id,
                    InputRate.effective_from <= datetime.combine(run.production_date, datetime.max.time(), tzinfo=timezone.utc)
                ).order_by(InputRate.effective_from.desc()).first()
                if rate_rec:
                    unit_rate = rate_rec.rate

            db.add(ProductionInput(
                run_id=run.id,
                input_type=row_dict.get("input_type", "OTHER"),
                item_id=item.id if item else None,
                grain_type_id=grain.id if grain else None,
                quantity=qty,
                uom=row_dict.get("uom", "KG"),
                unit_cost=unit_rate,
                total_cost=(qty * unit_rate).quantize(Decimal("0.01"))
            ))

        elif batch.import_type == "utility_readings":
            # Commit handler with proper fields matching UtilityReading model (C-01)
            meter = db.query(UtilityMeter).filter(UtilityMeter.meter_code == row_dict["meter_code"]).first()
            qty = Decimal(row_dict["quantity"])
            r_date = _parse_iso_date(row_dict.get("reading_date")) or now_utc.date()
            check_period_not_locked(db, r_date)

            tariff = db.query(UtilityTariff).filter(
                UtilityTariff.utility_type == meter.utility_type,
                UtilityTariff.is_active == True,
                UtilityTariff.effective_from <= datetime.combine(r_date, datetime.max.time(), tzinfo=timezone.utc)
            ).order_by(UtilityTariff.effective_from.desc()).first()

            tariff_rate = tariff.rate if tariff else Decimal("0.0000")
            total_cost = (qty * tariff_rate).quantize(Decimal("0.01"))

            db.add(UtilityReading(
                plant_code="BOKARO",
                meter_id=meter.id,
                reading_date=r_date,
                quantity=qty,
                uom=row_dict.get("uom", meter.uom),
                tariff_rate=tariff_rate,
                total_cost=total_cost,
                allocation_method=row_dict.get("allocation_method", "DIRECT_METER"),
                source_type="CSV_IMPORT",
                status="APPROVED",
                approved_by=user.username,
                created_by=user.username
            ))

        elif batch.import_type == "rate_master":
            item = db.query(InputItem).filter(InputItem.code == row_dict["item_code"]).first()
            rate = Decimal(row_dict["rate"])
            # Parse effective_from from CSV row (M-07)
            eff_dt = _parse_iso_datetime(row_dict.get("effective_from")) or now_utc

            db.add(InputRate(
                item_id=item.id,
                rate=rate,
                currency="INR",
                uom=row_dict.get("rate_uom", "KG"),
                effective_from=eff_dt
            ))

        elif batch.import_type == "grain_issues":
            grain = db.query(GrainType).filter(GrainType.code == row_dict["grain_type_code"]).first()
            loc_code = row_dict.get("location_code", "").strip()
            loc = None
            if loc_code:
                loc = db.query(StorageLocation).filter(StorageLocation.code == loc_code).first()
            if not loc:
                loc = db.query(StorageLocation).filter(StorageLocation.plant_code == "BOKARO", StorageLocation.active == True).first()

            qty = Decimal(row_dict["quantity_kg"])
            issue_date = _parse_iso_date(row_dict.get("issue_date")) or now_utc.date()
            check_period_not_locked(db, issue_date)

            balance = get_or_create_stock_balance(db, grain.id, loc.id)
            if balance.available_quantity_kg < qty:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient available stock for grain '{grain.code}' in location '{loc.code}'. Requested: {qty} kg, Available: {balance.available_quantity_kg} kg"
                )

            unit_cost = balance.moving_weighted_average_cost
            balance.available_quantity_kg -= qty

            # Decrement lot current_quantity_kg where available
            lot = db.query(InventoryLot).filter(
                InventoryLot.grain_type_id == grain.id,
                InventoryLot.location_id == loc.id,
                InventoryLot.status == "AVAILABLE",
                InventoryLot.current_quantity_kg > 0
            ).order_by(InventoryLot.created_at.asc()).first()
            if lot:
                lot_deduct = min(lot.current_quantity_kg, qty)
                lot.current_quantity_kg -= lot_deduct
                if lot.current_quantity_kg == 0:
                    lot.status = "DEPLETED"

            # Use canonical ISSUE_PRODUCTION enum (H-01)
            db.add(StockMovement(
                movement_number=f"MOV-ISS-{datetime.now().strftime('%Y%m%d%H%M%S')}-{r.row_number}",
                plant_code="BOKARO",
                movement_type="ISSUE_PRODUCTION",
                grain_type_id=grain.id,
                lot_id=lot.id if lot else None,
                from_location_id=loc.id if loc else None,
                quantity_kg=qty,
                unit_cost=unit_cost,
                total_cost=(qty * unit_cost).quantize(Decimal("0.01")),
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
