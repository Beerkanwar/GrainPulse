from datetime import datetime, date, timezone
from typing import Union
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.db.models.costing import PeriodLock

def check_period_not_locked(db: Session, target_date: Union[datetime, date, str]) -> None:
    """
    Business Constraint:
    Ensures that the target transaction date does not fall within a locked accounting period.
    Freezes all operational postings, additions, and modifications in locked periods.
    Raises HTTPException(400) if the period is locked.
    """
    if target_date is None:
        target_date = datetime.now(timezone.utc)
    elif isinstance(target_date, str):
        try:
            target_date = datetime.fromisoformat(target_date)
        except Exception:
            target_date = datetime.now(timezone.utc)
    elif isinstance(target_date, date) and not isinstance(target_date, datetime):
        target_date = datetime.combine(target_date, datetime.min.time(), tzinfo=timezone.utc)

    if target_date.tzinfo is None:
        target_date = target_date.replace(tzinfo=timezone.utc)

    locked = db.query(PeriodLock).filter(
        PeriodLock.status == "LOCKED",
        PeriodLock.period_start <= target_date,
        PeriodLock.period_end >= target_date
    ).first()

    if locked:
        raise HTTPException(
            status_code=400,
            detail=f"Accounting period '{locked.period_name}' is LOCKED by Finance. "
                   f"No new transactions, stock movements, or modifications are permitted for date {target_date.date()}."
        )

