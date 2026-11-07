import pytest
from decimal import Decimal
from fastapi import HTTPException

from app.modules.procurement.service import (
    calculate_net_weight, calculate_landed_amount, calculate_landed_cost_per_kg,
    calculate_quality_normalized_cost
)
from app.modules.inventory.service import calculate_new_mwa
from app.modules.production.service import calculate_production_output_volumes
from app.modules.utilities.service import calculate_utility_quantity, calculate_utility_cost

def test_tc001_weighbridge_net_weight_calculation():
    """TC-001: Gross 42,180 kg; tare 15,120 kg -> net = 27,060 kg"""
    gross = Decimal("42180.000")
    tare = Decimal("15120.000")
    net = calculate_net_weight(gross, tare)
    assert net == Decimal("27060.000")

def test_tc002_invalid_weighment_rejection():
    """TC-002: Gross <= tare or negative weights must raise HTTPException(400)"""
    with pytest.raises(HTTPException) as exc:
        calculate_net_weight(Decimal("15000"), Decimal("15000"))
    assert exc.value.status_code == 400

    with pytest.raises(HTTPException) as exc:
        calculate_net_weight(Decimal("14000"), Decimal("15000"))
    assert exc.value.status_code == 400

    with pytest.raises(HTTPException) as exc:
        calculate_net_weight(Decimal("0"), Decimal("15000"))
    assert exc.value.status_code == 400

def test_tc003_landed_cost_calculation():
    """
    TC-003: Invoice base 756,000; freight 18,000; handling 2,500; accepted 27,060 kg.
    Recoverable GST (136,080) excluded by default.
    Total eligible landed amount = 756,000 + 18,000 + 2,500 = 776,500.
    Cost/kg = 776,500 / 27,060 = 28.6955 ₹/kg.
    """
    landed_amt = calculate_landed_amount(
        invoice_base_amount=Decimal("756000.00"),
        freight_amount=Decimal("18000.00"),
        unloading_amount=Decimal("2500.00"),
        non_recoverable_tax_amount=Decimal("0.00"),
        discount_amount=Decimal("0.00")
    )
    assert landed_amt == Decimal("776500.00")

    cost_per_kg = calculate_landed_cost_per_kg(landed_amt, Decimal("27060.000"))
    expected_cost = (Decimal("776500.00") / Decimal("27060.000")).quantize(Decimal("0.0001"))
    assert cost_per_kg == expected_cost
    assert cost_per_kg == Decimal("28.6955")

def test_tc008_moving_weighted_average_mwa_valuation():
    """
    TC-008: Opening 10,000 kg @ ₹25/kg; receipt 10,000 kg @ ₹28/kg.
    MWA = ((10,000 * 25) + (10,000 * 28)) / 20,000 = 530,000 / 20,000 = ₹26.50/kg.
    """
    new_mwa = calculate_new_mwa(
        old_qty=Decimal("10000"),
        old_mwa=Decimal("25.0000"),
        new_qty=Decimal("10000"),
        new_cost=Decimal("28.0000")
    )
    assert new_mwa == Decimal("26.5000")

def test_tc010_absolute_alcohol_and_standard_volume():
    """
    TC-010: Standard volume 24,500 L at ABV 99.6%.
    KL product = 24.5; KLAA = 24.402.
    """
    saleable_kl, saleable_klaa = calculate_production_output_volumes(
        standard_volume_l=Decimal("24500.000"),
        saleable_standard_volume_l=Decimal("24500.000"),
        rejected_standard_volume_l=Decimal("0.000"),
        abv_percent=Decimal("99.6")
    )
    assert saleable_kl == Decimal("24.5000")
    assert saleable_klaa == Decimal("24.4020")

def test_tc011_missing_abv_yields_none_klaa():
    """TC-011: When ABV is None, KLAA must be None rather than 0"""
    saleable_kl, saleable_klaa = calculate_production_output_volumes(
        standard_volume_l=Decimal("24500.000"),
        saleable_standard_volume_l=Decimal("24500.000"),
        abv_percent=None
    )
    assert saleable_kl == Decimal("24.5000")
    assert saleable_klaa is None

def test_tc018_meter_rollover_calculation():
    """
    TC-018: Closing reading lower than opening with configured rollover.
    Opening: 99,800; Closing: 250; Rollover Limit: 100,000.
    Quantity = (100,000 - 99,800) + 250 = 200 + 250 = 450.
    """
    qty = calculate_utility_quantity(
        start_reading=Decimal("99800"),
        end_reading=Decimal("250"),
        rollover_limit=Decimal("100000")
    )
    assert qty == Decimal("450")

    # Without rollover limit, must reject
    with pytest.raises(HTTPException):
        calculate_utility_quantity(
            start_reading=Decimal("99800"),
            end_reading=Decimal("250"),
            rollover_limit=None
        )

