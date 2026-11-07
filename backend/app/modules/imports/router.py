from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List, Optional
import csv
import io

from app.core.config import settings
from app.db.session import get_db
from app.db.models.imports import ImportBatch, ImportRow
from app.db.models.user import User
from app.core.auth import get_current_user, require_permission
from app.core.rbac import PermissionEnum
from app.modules.imports.service import parse_and_validate_csv, commit_import_batch

router = APIRouter(prefix="/imports", tags=["Data Import Engine"])

class ImportRowResponse(BaseModel):
    id: str
    row_number: int
    source_id: Optional[str] = None
    raw_payload: str
    status: str
    error_message: Optional[str] = None

    class Config:
        from_attributes = True

class ImportBatchResponse(BaseModel):
    id: str
    import_type: str
    filename: str
    idempotency_key: str
    total_rows: int
    valid_rows: int
    error_rows: int
    status: str
    committed_by: Optional[str] = None
    rows: List[ImportRowResponse] = []

    class Config:
        from_attributes = True

@router.get("", response_model=List[ImportBatchResponse])
def get_import_batches(
    import_type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.IMPORTS_VIEW))
):
    query = db.query(ImportBatch)
    if import_type:
        query = query.filter(ImportBatch.import_type == import_type)
    return query.order_by(ImportBatch.created_at.desc()).limit(50).all()

@router.post("/upload/{import_type}", response_model=ImportBatchResponse)
async def upload_csv_file(
    import_type: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.IMPORTS_CREATE))
):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files (.csv) are supported for import")

    file_bytes = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"Uploaded file exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB}MB"
        )

    batch = parse_and_validate_csv(
        db=db,
        import_type=import_type,
        file_bytes=file_bytes,
        filename=file.filename,
        user=current_user
    )
    return batch

@router.get("/{batch_id}/preview", response_model=ImportBatchResponse)
def get_batch_preview(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.IMPORTS_VIEW))
):
    batch = db.query(ImportBatch).filter(ImportBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found")
    return batch

@router.post("/{batch_id}/commit", response_model=ImportBatchResponse)
def commit_batch_endpoint(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.IMPORTS_COMMIT))
):
    return commit_import_batch(db, batch_id, current_user)

@router.get("/{batch_id}/errors")
def download_batch_errors(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.IMPORTS_VIEW))
):
    batch = db.query(ImportBatch).filter(ImportBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found")

    error_rows = db.query(ImportRow).filter(
        ImportRow.batch_id == batch.id,
        ImportRow.status == "ERROR"
    ).order_by(ImportRow.row_number.asc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Row Number", "Source ID", "Error Message", "Raw Data"])
    for r in error_rows:
        writer.writerow([r.row_number, r.source_id, r.error_message, r.raw_payload])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={batch.filename}_errors.csv"}
    )

