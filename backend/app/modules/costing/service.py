from decimal import Decimal
from typing import Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
from datetime import datetime, timezone
import logging

from app.db.models.costing import CostCalculation, CostPolicyVersion, PeriodLock
from app.db.models.production import ProductionRun, ProductionInput, ProductionOutput
from app.db.models.utilities import UtilityReading, UtilityMeter
from app.db.models.user import User
from app.modules.audit.service import log_audit_event

logger = logging.getLogger("grainpulse.costing")

def execute_production_costing(
    db: Session,
    production_run_id: str,
    user: Optional[User] = None
) -> CostCalculation:
    """
    Executes high-precision costing for a production run implementing all Document 03 formulas.
    Uses Python Decimal throughout and stores in NUMERIC fields.
    """
    run = db.query(ProductionRun).filter(ProductionRun.id == production_run_id).first()
    if not run:
        raise ValueError(f"Production run {production_run_id} not found")

    now_utc = datetime.now(timezone.utc)
    prod_dt = datetime.combine(run.production_date, datetime.max.time(), tzinfo=timezone.utc)

    # 1. Fetch active Cost Policy matching run date and plant (H-09)
    policy = db.query(CostPolicyVersion).filter(
        CostPolicyVersion.plant_code == run.plant_code,
        CostPolicyVersion.is_active == True,
        CostPolicyVersion.effective_from <= prod_dt
    ).order_by(CostPolicyVersion.effective_from.desc()).first()

    if not policy:
        # Fallback to general active policy
        policy = db.query(CostPolicyVersion).filter(
            CostPolicyVersion.is_active == True,
            CostPolicyVersion.effective_from <= prod_dt
        ).order_by(CostPolicyVersion.effective_from.desc()).first()

    # 2. Material Costs Breakdown
    grain_cost = Decimal("0.00")
    total_grain_kg = Decimal("0.0000")
    chemicals_cost = Decimal("0.00")
    enzymes_cost = Decimal("0.00")
    other_consumables_cost = Decimal("0.00")

    for inp in run.inputs:
        cost = Decimal(str(inp.total_cost or 0))
        qty = Decimal(str(inp.quantity or 0))

        if inp.input_type == "GRAIN":
            grain_cost += cost
            total_grain_kg += qty
        elif inp.input_type in ["CHEMICAL", "ANTIFOAM"]:
            chemicals_cost += cost
        elif inp.input_type == "ENZYME":
            enzymes_cost += cost
        else: # YEAST, NUTRIENT, OTHER
            other_consumables_cost += cost

    direct_material_cost = grain_cost + chemicals_cost + enzymes_cost + other_consumables_cost

    # 3. Utilities Costs Breakdown
    steam_cost = Decimal("0.00")
    total_steam_kg = Decimal("0.0000")
    electricity_cost = Decimal("0.00")
    total_power_kwh = Decimal("0.0000")
    water_cost = Decimal("0.00")
    total_water_m3 = Decimal("0.0000")
    boiler_fuel_cost = Decimal("0.00")

    readings = db.query(UtilityReading).filter(
        UtilityReading.production_run_id == run.id
    ).all()

    for r in readings:
        u_type = r.meter.utility_type if r.meter else ""
        cost = Decimal(str(r.total_cost or 0))
        qty = Decimal(str(r.quantity or 0))

        if u_type == "STEAM":
            steam_cost += cost
            # Check UOM: if MT, convert to KG
            total_steam_kg += qty * Decimal("1000") if r.uom.upper() == "MT" else qty
        elif u_type in ["ELECTRICITY_GRID", "ELECTRICITY_CAPTIVE"]:
            electricity_cost += cost
            total_power_kwh += qty * Decimal("1000") if r.uom.upper() == "MWH" else qty
        elif u_type == "ELECTRICITY_EXPORT":
            # Grid export is revenue credit offset against variable energy cost (H-10)
            electricity_cost -= cost
            total_power_kwh -= qty * Decimal("1000") if r.uom.upper() == "MWH" else qty
        elif u_type == "WATER":
            water_cost += cost
            total_water_m3 += qty
        elif u_type == "BOILER_FUEL":
            boiler_fuel_cost += cost

    utility_cost = steam_cost + electricity_cost + water_cost + boiler_fuel_cost

    # DDGS Byproduct Credit handling according to policy mode (H-09)
    ddgs_credit = Decimal("0.00")
    if policy and policy.byproduct_credit_mode == "NET_OFF_COST" and run.ddgs_records:
        for ddgs in run.ddgs_records:
            ddgs_credit += (Decimal(str(ddgs.saleable_stock_kg or ddgs.quantity_kg or 0)) * Decimal("22.00")).quantize(Decimal("0.01"))

    # 4. Total Variable Manufacturing Cost
    variable_mfg_cost = direct_material_cost + utility_cost - ddgs_credit

    # 5. Output Basis (Standard Volume & Absolute Alcohol)
    saleable_kl = Decimal("0.0000")
    saleable_klaa = None
    has_abv = False

    for out in run.outputs:
        saleable_kl += Decimal(str(out.saleable_kl or 0))
        if out.saleable_klaa is not None:
            if saleable_klaa is None:
                saleable_klaa = Decimal("0.0000")
            saleable_klaa += Decimal(str(out.saleable_klaa))
            has_abv = True

    # 6. Unit Costs and Specific Intensities
    cost_per_kl = None
    cost_per_klaa = None
    grain_kg_per_kl = None
    grain_kg_per_klaa = None
    steam_kg_per_kl = None
    power_kwh_per_kl = None
    water_m3_per_kl = None

    missing_reasons = []

    if saleable_kl > Decimal("0"):
        cost_per_kl = (variable_mfg_cost / saleable_kl).quantize(Decimal("0.01"))
        grain_kg_per_kl = (total_grain_kg / saleable_kl).quantize(Decimal("0.0001"))
        steam_kg_per_kl = (total_steam_kg / saleable_kl).quantize(Decimal("0.0001"))
        power_kwh_per_kl = (total_power_kwh / saleable_kl).quantize(Decimal("0.0001"))
        water_m3_per_kl = (total_water_m3 / saleable_kl).quantize(Decimal("0.0001"))
    else:
        missing_reasons.append("Saleable KL is zero or unrecorded")

    if saleable_klaa is not None and saleable_klaa > Decimal("0"):
        cost_per_klaa = (variable_mfg_cost / saleable_klaa).quantize(Decimal("0.01"))
        grain_kg_per_klaa = (total_grain_kg / saleable_klaa).quantize(Decimal("0.0001"))
    elif not has_abv:
        missing_reasons.append("Alcohol strength (ABV % v/v) is missing; KLAA cannot be computed")

    if total_grain_kg <= Decimal("0"):
        missing_reasons.append("Grain input consumption not recorded for run")
    if utility_cost <= Decimal("0"):
        missing_reasons.append("Utility readings not linked or zero")

    completeness = "COMPLETE"
    if missing_reasons:
        completeness = "INCOMPLETE" if saleable_kl <= Decimal("0") else "PROVISIONAL"

    # Check if period is locked
    locked_period = db.query(PeriodLock).filter(
        PeriodLock.status == "LOCKED",
        PeriodLock.period_start <= run.production_date,
        PeriodLock.period_end >= run.production_date
    ).first()

    if locked_period:
        completeness = "LOCKED"

    # 7. Upsert Cost Calculation
    calc = db.query(CostCalculation).filter(CostCalculation.production_run_id == run.id).first()
    if not calc:
        calc = CostCalculation(
            plant_code="BOKARO",
            production_run_id=run.id,
            calculation_date=run.production_date,
            formula_version="GP-FORMULA-v1.0",
            policy_version_id=policy.id if policy else None,
            calculated_at=now_utc
        )
        db.add(calc)

    calc.grain_cost = grain_cost
    calc.chemicals_cost = chemicals_cost
    calc.enzymes_cost = enzymes_cost
    calc.other_consumables_cost = other_consumables_cost
    calc.direct_material_cost = direct_material_cost

    calc.steam_cost = steam_cost
    calc.electricity_cost = electricity_cost
    calc.water_cost = water_cost
    calc.boiler_fuel_cost = boiler_fuel_cost
    calc.utility_cost = utility_cost

    calc.variable_manufacturing_cost = variable_mfg_cost
    calc.saleable_kl = saleable_kl
    calc.saleable_klaa = saleable_klaa

    calc.cost_per_kl = cost_per_kl
    calc.cost_per_klaa = cost_per_klaa
    calc.grain_kg_per_kl = grain_kg_per_kl
    calc.grain_kg_per_klaa = grain_kg_per_klaa
    calc.steam_kg_per_kl = steam_kg_per_kl
    calc.power_kwh_per_kl = power_kwh_per_kl
    calc.water_m3_per_kl = water_m3_per_kl

    calc.completeness_status = completeness
    calc.missing_inputs_reason = "; ".join(missing_reasons) if missing_reasons else None
    calc.calculated_at = now_utc

    if completeness == "COMPLETE":
        run.status = "COSTED"
    elif completeness == "PROVISIONAL":
        run.status = "COSTED_PROVISIONAL"

    log_audit_event(
        db=db,
        action="CALCULATE_COST",
        entity_type="COST_CALCULATION",
        entity_id=calc.id,
        actor=user,
        after_state={
            "run_id": run.id,
            "variable_mfg_cost": str(variable_mfg_cost),
            "cost_per_kl": str(cost_per_kl),
            "cost_per_klaa": str(cost_per_klaa),
            "completeness": completeness
        },
        reason="Computed production run variable manufacturing cost"
    )

    db.flush()
    return calc

