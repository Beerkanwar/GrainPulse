import pytest
from decimal import Decimal
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi import HTTPException

from app.db.base import Base
from app.db.models.plant import Plant
from app.db.models.user import User
from app.db.models.masters import Supplier, GrainType, StorageLocation
from app.db.models.imports import ImportBatch, ImportRow
from app.modules.imports.service import parse_and_validate_csv, commit_import_batch

@pytest.fixture
def import_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()

    plant = Plant(code="BOKARO", name="Bokaro Plant", active=True)
    grain = GrainType(code="BROKEN_RICE", name="Broken Rice", default_uom="KG", standard_moisture_pct=Decimal("14.0"), plant_code="BOKARO")
    supplier = Supplier(code="SUP-001", name="Kisan Agro Traders", active=True, plant_code="BOKARO")
    silo = StorageLocation(code="WH-SILO-01", name="Silo 1", location_type="AVAILABLE", active=True, plant_code="BOKARO")

    session.add_all([plant, grain, supplier, silo])
    session.commit()
    yield session
    session.close()

def test_tc014_and_tc015_csv_import_validation_and_duplicate_detection(import_db):
    """
    TC-015: Row with unknown supplier must produce an ERROR status with detailed message.
    TC-014: Re-upload of identical file must be detected and rejected.
    """
    mock_user = User(username="admin", email="admin@bsaipl.com", full_name="Admin", hashed_password="pw")

    # CSV with 1 valid row (SUP-001) and 1 invalid row (SUP-999)
    csv_content = (
        "source_id,receipt_date,supplier_code,grain_type_code,vehicle_number,gross_weight_kg,tare_weight_kg,weighbridge_ticket\n"
        "ROW-01,2026-11-07,SUP-001,BROKEN_RICE,JH09AB1234,42000,15000,WB-001\n"
        "ROW-02,2026-11-07,SUP-999,BROKEN_RICE,JH09AB5678,40000,14000,WB-002\n"
    ).encode("utf-8")

    batch = parse_and_validate_csv(
        db=import_db,
        import_type="grain_receipts",
        file_bytes=csv_content,
        filename="test_receipts.csv",
        user=mock_user
    )

    assert batch.total_rows == 2
    assert batch.valid_rows == 1
    assert batch.error_rows == 1

    rows = import_db.query(ImportRow).filter(ImportRow.batch_id == batch.id).order_by(ImportRow.row_number.asc()).all()
    assert rows[0].status == "VALID"
    assert rows[1].status == "ERROR"
    assert "Unknown supplier_code: 'SUP-999'" in rows[1].error_message

    # TC-014: Commit valid rows
    commit_import_batch(import_db, batch.id, mock_user)
    assert batch.status == "COMMITTED"

    # Re-upload same file should be blocked as duplicate
    with pytest.raises(HTTPException) as exc:
        parse_and_validate_csv(
            db=import_db,
            import_type="grain_receipts",
            file_bytes=csv_content,
            filename="test_receipts.csv",
            user=mock_user
        )
    assert exc.value.status_code == 400
    assert "already been imported" in exc.value.detail

