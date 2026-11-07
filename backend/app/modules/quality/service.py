from decimal import Decimal
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException
from datetime import datetime, timezone

from app.db.models.quality import (
    QualitySample, QualityResult, QualitySpecification, QualitySpecificationParameter
)
from app.db.models.procurement import GoodsReceipt
from app.db.models.user import User
from app.modules.procurement.service import calculate_landed_cost_per_kg
from app.modules.audit.service import log_audit_event
from app.core.governance import check_period_not_locked

def evaluate_test_result(param: QualitySpecificationParameter, value: Decimal) -> bool:
    """Evaluates whether numeric test value satisfies specification parameter thresholds"""
    if param.min_value is not None and value < param.min_value:
        return False
    if param.max_value is not None and value > param.max_value:
        return False
    return True

def record_sample_decision(
    db: Session,
    sample_id: str,
    decision: str, # ACCEPTED, ACCEPTED_WITH_DEVIATION, REJECTED
    user: User,
    accepted_weight_kg: Optional[Decimal] = None,
    rejected_weight_kg: Optional[Decimal] = None,
    deviation_reason: Optional[str] = None,
    remarks: Optional[str] = None
) -> QualitySample:
    sample = db.query(QualitySample).filter(QualitySample.id == sample_id).first()
    if not sample:
        raise HTTPException(status_code=404, detail="Quality sample not found")

    if sample.status not in ("PENDING", "UNDER_TEST"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot record decision for sample already in '{sample.status}' status"
        )

    if decision not in ["ACCEPTED", "ACCEPTED_WITH_DEVIATION", "REJECTED"]:
        raise HTTPException(status_code=400, detail="Decision must be ACCEPTED, ACCEPTED_WITH_DEVIATION, or REJECTED")

    if decision == "ACCEPTED_WITH_DEVIATION" and not deviation_reason:
        raise HTTPException(status_code=400, detail="Deviation reason is mandatory for ACCEPTED_WITH_DEVIATION")

    now_utc = datetime.now(timezone.utc)

    # Update linked GoodsReceipt if applicable with state machine enforcement (C-06)
    if sample.receipt_id:
        receipt = db.query(GoodsReceipt).filter(GoodsReceipt.id == sample.receipt_id).first()
        if receipt:
            if receipt.status in ("POSTED", "REJECTED", "CANCELLED"):
                raise HTTPException(
                    status_code=400,
                    detail=f"Cannot record quality decision for receipt in '{receipt.status}' status"
                )
            if receipt.receipt_date:
                check_period_not_locked(db, receipt.receipt_date)

            if decision == "REJECTED":
                receipt.status = "REJECTED"
                receipt.accepted_weight_kg = Decimal("0.0000")
                receipt.rejected_weight_kg = receipt.net_weight_kg
                receipt.landed_cost_per_kg = Decimal("0.0000")
            else: # ACCEPTED or ACCEPTED_WITH_DEVIATION
                receipt.status = decision
                acc_wt = Decimal(str(accepted_weight_kg)) if accepted_weight_kg is not None else receipt.net_weight_kg
                rej_wt = Decimal(str(rejected_weight_kg)) if rejected_weight_kg is not None else Decimal("0.0000")

                if acc_wt + rej_wt > receipt.net_weight_kg:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Accepted weight ({acc_wt}) + rejected weight ({rej_wt}) cannot exceed net weight ({receipt.net_weight_kg})"
                    )

                receipt.accepted_weight_kg = acc_wt
                receipt.rejected_weight_kg = rej_wt
                receipt.landed_cost_per_kg = calculate_landed_cost_per_kg(
                    receipt.eligible_landed_amount,
                    receipt.accepted_weight_kg
                )

            receipt.updated_by = user.username

    sample.status = decision
    sample.decision_by = user.username
    sample.decision_at = now_utc
    sample.deviation_reason = deviation_reason
    if remarks is not None:
        sample.remarks = remarks
    sample.updated_by = user.username

    log_audit_event(
        db=db,
        action="DECISION",
        entity_type="QUALITY_SAMPLE",
        entity_id=sample.id,
        actor=user,
        after_state={"decision": decision, "deviation_reason": deviation_reason, "remarks": remarks},
        reason=f"Recorded QC decision '{decision}'"
    )

    db.commit()
    db.refresh(sample)
    return sample

