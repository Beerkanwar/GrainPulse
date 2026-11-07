from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import List, Optional
from decimal import Decimal
from datetime import datetime

from app.db.session import get_db
from app.db.models.quality import (
    QualitySample, QualityResult, QualitySpecification, QualitySpecificationParameter
)
from app.db.models.user import User
from app.core.auth import get_current_user, require_permission
from app.core.rbac import PermissionEnum
from app.modules.quality.service import record_sample_decision, evaluate_test_result

router = APIRouter(prefix="/quality", tags=["Quality Control"])

class TestResultCreate(BaseModel):
    parameter_code: str
    parameter_name: str
    numeric_value: Optional[Decimal] = None
    text_value: Optional[str] = None
    uom: str = "%"
    method: Optional[str] = "NIR Spectrometry"
    notes: Optional[str] = None

class TestResultResponse(BaseModel):
    id: str
    parameter_code: str
    parameter_name: str
    numeric_value: Optional[Decimal] = None
    text_value: Optional[str] = None
    uom: str
    method: Optional[str] = None
    is_passed: bool
    notes: Optional[str] = None

    class Config:
        from_attributes = True

class QualityDecisionRequest(BaseModel):
    decision: str # ACCEPTED, ACCEPTED_WITH_DEVIATION, REJECTED
    accepted_weight_kg: Optional[Decimal] = None
    rejected_weight_kg: Optional[Decimal] = None
    deviation_reason: Optional[str] = None
    remarks: Optional[str] = None

class QualitySampleResponse(BaseModel):
    id: str
    sample_number: str
    sample_type: str
    receipt_id: Optional[str] = None
    production_run_id: Optional[str] = None
    sample_date: datetime
    sampler_name: Optional[str] = None
    lab_name: Optional[str] = None
    test_method: Optional[str] = None
    spec_version_id: Optional[str] = None
    status: str
    decision_by: Optional[str] = None
    decision_at: Optional[datetime] = None
    deviation_reason: Optional[str] = None
    remarks: Optional[str] = None
    results: List[TestResultResponse] = []

    class Config:
        from_attributes = True

@router.get("/samples", response_model=List[QualitySampleResponse])
def get_quality_samples(
    status_filter: Optional[str] = None,
    receipt_id: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.QUALITY_VIEW))
):
    query = db.query(QualitySample)
    if status_filter:
        query = query.filter(QualitySample.status == status_filter)
    if receipt_id:
        query = query.filter(QualitySample.receipt_id == receipt_id)
    return query.order_by(QualitySample.sample_date.desc()).offset(offset).limit(limit).all()

@router.get("/samples/{sample_id}", response_model=QualitySampleResponse)
def get_sample_by_id(
    sample_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.QUALITY_VIEW))
):
    sample = db.query(QualitySample).filter(QualitySample.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Quality sample not found")
    return sample

@router.post("/samples/{sample_id}/results", response_model=QualitySampleResponse)
def add_test_results(
    sample_id: str,
    results: List[TestResultCreate],
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.QUALITY_CREATE))
):
    sample = db.query(QualitySample).filter(QualitySample.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Quality sample not found")

    # Fetch active spec parameters if spec is linked
    params_map = {}
    if sample.spec_version_id:
        spec_params = db.query(QualitySpecificationParameter).filter(
            QualitySpecificationParameter.specification_id == sample.spec_version_id
        ).all()
        params_map = {p.parameter_code: p for p in spec_params}

    for res_in in results:
        # Check against spec if parameter exists
        passed = True
        if res_in.parameter_code in params_map and res_in.numeric_value is not None:
            passed = evaluate_test_result(params_map[res_in.parameter_code], res_in.numeric_value)

        # Check if result already recorded for this parameter
        existing = db.query(QualityResult).filter(
            QualityResult.sample_id == sample.id,
            QualityResult.parameter_code == res_in.parameter_code
        ).first()

        if existing:
            existing.numeric_value = res_in.numeric_value
            existing.text_value = res_in.text_value
            existing.uom = res_in.uom
            existing.method = res_in.method
            existing.is_passed = passed
            existing.notes = res_in.notes
        else:
            db.add(QualityResult(
                sample_id=sample.id,
                parameter_code=res_in.parameter_code,
                parameter_name=res_in.parameter_name,
                numeric_value=res_in.numeric_value,
                text_value=res_in.text_value,
                uom=res_in.uom,
                method=res_in.method,
                is_passed=passed,
                notes=res_in.notes
            ))

    db.commit()
    db.refresh(sample)
    return sample

@router.post("/samples/{sample_id}/decision", response_model=QualitySampleResponse)
def submit_sample_decision(
    sample_id: str,
    payload: QualityDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.QUALITY_APPROVE))
):
    return record_sample_decision(
        db=db,
        sample_id=sample_id,
        decision=payload.decision,
        user=current_user,
        accepted_weight_kg=payload.accepted_weight_kg,
        rejected_weight_kg=payload.rejected_weight_kg,
        deviation_reason=payload.deviation_reason,
        remarks=payload.remarks
    )

