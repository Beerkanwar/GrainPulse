from decimal import Decimal
from typing import Optional
from fastapi import HTTPException

def calculate_utility_quantity(
    start_reading: Optional[Decimal],
    end_reading: Optional[Decimal],
    direct_quantity: Optional[Decimal] = None,
    rollover_limit: Optional[Decimal] = None
) -> Decimal:
    """
    Computes utility consumption quantity:
    - If direct_quantity is provided, uses that.
    - Otherwise calculates end_reading - start_reading.
    - If end < start, checks for rollover limit.
    """
    if direct_quantity is not None:
        qty = Decimal(str(direct_quantity))
        if qty < Decimal("0"):
            raise HTTPException(status_code=400, detail="Utility quantity cannot be negative")
        return qty

    if start_reading is None or end_reading is None:
        raise HTTPException(status_code=400, detail="Either direct quantity or start and end meter readings must be provided")

    start = Decimal(str(start_reading))
    end = Decimal(str(end_reading))

    if end >= start:
        return end - start
    else:
        # Meter rollover condition
        if rollover_limit is not None and rollover_limit > Decimal("0"):
            limit = Decimal(str(rollover_limit))
            return (limit - start) + end
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Closing reading ({end}) is lower than opening reading ({start}). Meter rollover is not configured."
            )

def calculate_utility_cost(quantity: Decimal, tariff_rate: Decimal) -> Decimal:
    qty = Decimal(str(quantity or 0))
    rate = Decimal(str(tariff_rate or 0))
    return (qty * rate).quantize(Decimal("0.01"))

