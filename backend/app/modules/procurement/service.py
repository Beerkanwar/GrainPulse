from decimal import Decimal
from typing import Optional, Tuple
from fastapi import HTTPException

def calculate_net_weight(gross_weight_kg: Decimal, tare_weight_kg: Decimal) -> Decimal:
    """
    Computes net weighbridge weight in kg.
    Enforces business constraint: gross > tare > 0.
    """
    if gross_weight_kg is None or tare_weight_kg is None:
        raise HTTPException(status_code=400, detail="Both gross weight and tare weight must be provided")

    gross = Decimal(str(gross_weight_kg))
    tare = Decimal(str(tare_weight_kg))

    if gross <= Decimal("0"):
        raise HTTPException(status_code=400, detail="Gross weight must be greater than zero")
    if tare <= Decimal("0"):
        raise HTTPException(status_code=400, detail="Tare weight must be greater than zero")
    if gross <= tare:
        raise HTTPException(
            status_code=400,
            detail=f"Gross weight ({gross} kg) must be strictly greater than tare weight ({tare} kg)"
        )

    return gross - tare

def calculate_landed_amount(
    invoice_base_amount: Decimal,
    freight_amount: Decimal = Decimal("0"),
    unloading_amount: Decimal = Decimal("0"),
    non_recoverable_tax_amount: Decimal = Decimal("0"),
    other_approved_charges: Decimal = Decimal("0"),
    discount_amount: Decimal = Decimal("0"),
    include_freight: bool = True,
    include_unloading: bool = True
) -> Decimal:
    """
    Computes eligible landed cost amount as per Document 03 formula:
    eligible_landed_amount = invoice_base + freight + unloading + non_recoverable_tax + other - discount.
    Recoverable GST is excluded by default.
    """
    base = Decimal(str(invoice_base_amount or 0))
    freight = Decimal(str(freight_amount or 0)) if include_freight else Decimal("0")
    unloading = Decimal(str(unloading_amount or 0)) if include_unloading else Decimal("0")
    non_rec_tax = Decimal(str(non_recoverable_tax_amount or 0))
    other = Decimal(str(other_approved_charges or 0))
    discount = Decimal(str(discount_amount or 0))

    if base < Decimal("0"):
        raise HTTPException(status_code=400, detail="Invoice base amount cannot be negative")

    landed = base + freight + unloading + non_rec_tax + other - discount
    return max(Decimal("0.00"), landed)

def calculate_landed_cost_per_kg(landed_amount: Decimal, accepted_weight_kg: Decimal) -> Decimal:
    """
    Landed cost per accepted kg:
    landed_cost_per_kg = eligible_landed_amount / accepted_net_weight_kg
    """
    amt = Decimal(str(landed_amount or 0))
    weight = Decimal(str(accepted_weight_kg or 0))

    if weight <= Decimal("0"):
        return Decimal("0.0000")

    return (amt / weight).quantize(Decimal("0.0001"))

def calculate_quality_normalized_cost(
    landed_amount: Decimal,
    actual_net_kg: Decimal,
    actual_moisture_pct: Decimal,
    standard_moisture_pct: Decimal = Decimal("14.0")
) -> Tuple[Decimal, Decimal]:
    """
    Optional comparison formula:
    equivalent_weight = actual_net_kg * (100 - actual_moisture) / (100 - standard_moisture)
    normalised_cost = landed_amount / equivalent_weight
    Used for supplier comparison display only; never alters inventory ledger!
    """
    net_kg = Decimal(str(actual_net_kg or 0))
    act_m = Decimal(str(actual_moisture_pct or 0))
    std_m = Decimal(str(standard_moisture_pct or 14.0))
    amt = Decimal(str(landed_amount or 0))

    if net_kg <= Decimal("0") or act_m >= Decimal("100") or std_m >= Decimal("100"):
        return Decimal("0"), Decimal("0")

    eq_weight = (net_kg * (Decimal("100") - act_m) / (Decimal("100") - std_m)).quantize(Decimal("0.001"))
    if eq_weight <= Decimal("0"):
        return Decimal("0"), Decimal("0")

    norm_cost = (amt / eq_weight).quantize(Decimal("0.0001"))
    return eq_weight, norm_cost

