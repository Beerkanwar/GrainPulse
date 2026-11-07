from decimal import Decimal
from typing import Optional, Tuple
from fastapi import HTTPException

def calculate_production_output_volumes(
    standard_volume_l: Decimal,
    saleable_standard_volume_l: Decimal,
    rejected_standard_volume_l: Decimal = Decimal("0"),
    abv_percent: Optional[Decimal] = None
) -> Tuple[Decimal, Optional[Decimal]]:
    """
    Computes saleable KL and saleable KLAA from standard volume in litres:
    saleable_KL = saleable_standard_volume_l / 1000
    saleable_KLAA = saleable_standard_volume_l * (ABV_percent / 100) / 1000
    """
    std_vol = Decimal(str(standard_volume_l or 0))
    saleable_vol = Decimal(str(saleable_standard_volume_l or 0))
    rejected_vol = Decimal(str(rejected_standard_volume_l or 0))

    if std_vol < Decimal("0") or saleable_vol < Decimal("0"):
        raise HTTPException(status_code=400, detail="Volume values cannot be negative")

    if saleable_vol + rejected_vol > std_vol:
        raise HTTPException(
            status_code=400,
            detail=f"Saleable volume ({saleable_vol} L) + rejected volume ({rejected_vol} L) exceeds total standard volume ({std_vol} L)"
        )

    saleable_kl = (saleable_vol / Decimal("1000")).quantize(Decimal("0.0001"))

    saleable_klaa = None
    if abv_percent is not None:
        abv = Decimal(str(abv_percent))
        if abv < Decimal("0") or abv > Decimal("100"):
            raise HTTPException(status_code=400, detail=f"ABV percent ({abv}%) must be between 0 and 100")
        saleable_klaa = (saleable_vol * (abv / Decimal("100")) / Decimal("1000")).quantize(Decimal("0.0001"))

    return saleable_kl, saleable_klaa

