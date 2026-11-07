from fastapi import APIRouter, Depends, HTTPException, status, Query, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional, Dict, Any
from decimal import Decimal
from datetime import datetime, date, timedelta, timezone
import io
import pandas as pd

from app.db.session import get_db
from app.db.models.procurement import GoodsReceipt
from app.db.models.inventory import StockBalance, StockMovement
from app.db.models.production import ProductionRun, ProductionInput, ProductionOutput
from app.db.models.costing import CostCalculation, PeriodLock
from app.db.models.masters import Supplier, GrainType
from app.db.models.user import User
from app.core.auth import get_current_user, require_permission
from app.core.rbac import PermissionEnum

router = APIRouter(prefix="/analytics", tags=["Management Dashboard & Analytics"])

class ExecutiveSummaryResponse(BaseModel):
    total_grain_received_mt: Decimal
    total_grain_consumed_mt: Decimal
    total_ethanol_produced_kl: Decimal
    total_saleable_kl: Decimal
    total_saleable_klaa: Optional[Decimal] = None
    average_grain_intensity_kg_per_kl: Optional[Decimal] = None
    average_grain_intensity_kg_per_klaa: Optional[Decimal] = None
    average_cost_per_kl: Optional[Decimal] = None
    average_cost_per_klaa: Optional[Decimal] = None
    total_variable_manufacturing_cost: Decimal
    total_available_inventory_mt: Decimal
    current_mwa_cost_per_kg: Decimal
    completeness_badge: str # Complete, Provisional, Incomplete, Locked
    active_exceptions_count: int

class CostTrendPoint(BaseModel):
    date: str
    variable_cost_per_kl: Optional[Decimal] = None
    grain_cost_per_kl: Optional[Decimal] = None
    utility_cost_per_kl: Optional[Decimal] = None
    other_cost_per_kl: Optional[Decimal] = None
    saleable_kl: Decimal

class SupplierPerformanceRow(BaseModel):
    supplier_id: str
    supplier_code: str
    supplier_name: str
    accepted_quantity_mt: Decimal
    weighted_landed_cost_per_kg: Decimal
    receipts_count: int
    rejected_quantity_mt: Decimal
    rejection_rate_pct: Decimal

class UtilityIntensityPoint(BaseModel):
    date: str
    steam_kg_per_kl: Optional[Decimal] = None
    power_kwh_per_kl: Optional[Decimal] = None
    water_m3_per_kl: Optional[Decimal] = None

@router.get("/summary", response_model=ExecutiveSummaryResponse)
def get_executive_summary(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    grain_type_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.ANALYTICS_VIEW))
):
    # Default to current month or last 30 days
    if not end_date:
        end_date = datetime.now(timezone.utc).date()
    if not start_date:
        start_date = end_date.replace(day=1)

    start_dt = datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date, datetime.max.time()).replace(tzinfo=timezone.utc)

    # 1. Total Grain Received (from POSTED receipts)
    receipts_query = db.query(GoodsReceipt).filter(
        GoodsReceipt.status == "POSTED",
        GoodsReceipt.receipt_date >= start_dt,
        GoodsReceipt.receipt_date <= end_dt
    )
    if grain_type_id:
        receipts_query = receipts_query.filter(GoodsReceipt.grain_type_id == grain_type_id)

    posted_receipts = receipts_query.all()
    total_accepted_kg = sum([Decimal(str(r.accepted_weight_kg or 0)) for r in posted_receipts], Decimal("0"))
    total_received_mt = (total_accepted_kg / Decimal("1000")).quantize(Decimal("0.001"))

    # 2. Total Grain Consumed (from posted stock issues)
    movements_query = db.query(StockMovement).filter(
        StockMovement.movement_type == "ISSUE_PRODUCTION",
        StockMovement.posted_at >= start_dt,
        StockMovement.posted_at <= end_dt
    )
    if grain_type_id:
        movements_query = movements_query.filter(StockMovement.grain_type_id == grain_type_id)

    posted_issues = movements_query.all()
    total_consumed_kg = sum([Decimal(str(m.quantity_kg or 0)) for m in posted_issues], Decimal("0"))
    total_consumed_mt = (total_consumed_kg / Decimal("1000")).quantize(Decimal("0.001"))

    # 3. Production Outputs and Costing
    runs_query = db.query(ProductionRun).filter(
        ProductionRun.production_date >= start_date,
        ProductionRun.production_date <= end_date,
        ProductionRun.status.in_(["APPROVED", "COSTED"])
    )
    approved_runs = runs_query.all()

    total_produced_kl = Decimal("0.0000")
    total_saleable_kl = Decimal("0.0000")
    total_saleable_klaa = None
    has_klaa = False

    for r in approved_runs:
        for out in r.outputs:
            total_produced_kl += Decimal(str(out.standard_volume_l or 0)) / Decimal("1000")
            total_saleable_kl += Decimal(str(out.saleable_kl or 0))
            if out.saleable_klaa is not None:
                if total_saleable_klaa is None:
                    total_saleable_klaa = Decimal("0.0000")
                total_saleable_klaa += Decimal(str(out.saleable_klaa))
                has_klaa = True

    # 4. Total Cost and Intensities
    calc_query = db.query(CostCalculation).filter(
        CostCalculation.calculation_date >= start_date,
        CostCalculation.calculation_date <= end_date
    )
    calcs = calc_query.all()

    total_var_mfg_cost = sum([Decimal(str(c.variable_manufacturing_cost or 0)) for c in calcs], Decimal("0"))

    avg_cost_per_kl = None
    avg_cost_per_klaa = None
    avg_grain_per_kl = None
    avg_grain_per_klaa = None

    if total_saleable_kl > Decimal("0"):
        avg_cost_per_kl = (total_var_mfg_cost / total_saleable_kl).quantize(Decimal("0.01"))
        avg_grain_per_kl = (total_consumed_kg / total_saleable_kl).quantize(Decimal("0.0001"))

    if total_saleable_klaa is not None and total_saleable_klaa > Decimal("0"):
        avg_cost_per_klaa = (total_var_mfg_cost / total_saleable_klaa).quantize(Decimal("0.01"))
        avg_grain_per_klaa = (total_consumed_kg / total_saleable_klaa).quantize(Decimal("0.0001"))

    # 5. Inventory Balances
    balances_query = db.query(StockBalance)
    if grain_type_id:
        balances_query = balances_query.filter(StockBalance.grain_type_id == grain_type_id)
    balances = balances_query.all()

    total_avail_kg = sum([Decimal(str(b.available_quantity_kg or 0)) for b in balances], Decimal("0"))
    total_avail_mt = (total_avail_kg / Decimal("1000")).quantize(Decimal("0.001"))

    # Weighted average MWA cost
    current_mwa = Decimal("0.0000")
    if total_avail_kg > Decimal("0"):
        val = sum([Decimal(str(b.available_quantity_kg or 0)) * Decimal(str(b.moving_weighted_average_cost or 0)) for b in balances], Decimal("0"))
        current_mwa = (val / total_avail_kg).quantize(Decimal("0.0001"))

    # 6. Exceptions and Badges scoped to period (H-14)
    exceptions_count = db.query(GoodsReceipt).filter(
        GoodsReceipt.status.in_(["DRAFT", "QC_PENDING"]),
        GoodsReceipt.receipt_date >= start_dt,
        GoodsReceipt.receipt_date <= end_dt
    ).count()
    exceptions_count += db.query(ProductionRun).filter(
        ProductionRun.status.in_(["DRAFT", "SUBMITTED"]),
        ProductionRun.production_date >= start_date,
        ProductionRun.production_date <= end_date
    ).count()

    is_locked = db.query(PeriodLock).filter(
        PeriodLock.status == "LOCKED",
        PeriodLock.period_start <= start_date,
        PeriodLock.period_end >= end_date
    ).first()

    badge = "Complete"
    if is_locked:
        badge = "Locked"
    elif any(c.completeness_status == "PROVISIONAL" for c in calcs) or exceptions_count > 0:
        badge = "Provisional"
    elif any(c.completeness_status == "INCOMPLETE" for c in calcs) or not calcs:
        badge = "Incomplete"

    return ExecutiveSummaryResponse(
        total_grain_received_mt=total_received_mt,
        total_grain_consumed_mt=total_consumed_mt,
        total_ethanol_produced_kl=total_produced_kl.quantize(Decimal("0.0001")),
        total_saleable_kl=total_saleable_kl.quantize(Decimal("0.0001")),
        total_saleable_klaa=total_saleable_klaa.quantize(Decimal("0.0001")) if total_saleable_klaa else None,
        average_grain_intensity_kg_per_kl=avg_grain_per_kl,
        average_grain_intensity_kg_per_klaa=avg_grain_per_klaa,
        average_cost_per_kl=avg_cost_per_kl,
        average_cost_per_klaa=avg_cost_per_klaa,
        total_variable_manufacturing_cost=total_var_mfg_cost.quantize(Decimal("0.01")),
        total_available_inventory_mt=total_avail_mt,
        current_mwa_cost_per_kg=current_mwa,
        completeness_badge=badge,
        active_exceptions_count=exceptions_count
    )

@router.get("/cost-trends", response_model=List[CostTrendPoint])
def get_cost_trends(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.ANALYTICS_VIEW))
):
    if not end_date:
        end_date = datetime.now(timezone.utc).date()
    if not start_date:
        start_date = end_date - timedelta(days=30)

    calcs = db.query(CostCalculation).filter(
        CostCalculation.calculation_date >= start_date,
        CostCalculation.calculation_date <= end_date
    ).order_by(CostCalculation.calculation_date.asc()).all()

    # Aggregate by date
    date_map = {}
    for c in calcs:
        d_str = c.calculation_date.isoformat()
        if d_str not in date_map:
            date_map[d_str] = {
                "var_cost": Decimal("0"),
                "grain_cost": Decimal("0"),
                "util_cost": Decimal("0"),
                "other_cost": Decimal("0"),
                "saleable_kl": Decimal("0")
            }
        date_map[d_str]["var_cost"] += Decimal(str(c.variable_manufacturing_cost or 0))
        date_map[d_str]["grain_cost"] += Decimal(str(c.grain_cost or 0))
        date_map[d_str]["util_cost"] += Decimal(str(c.utility_cost or 0))
        date_map[d_str]["other_cost"] += Decimal(str(c.chemicals_cost or 0)) + Decimal(str(c.enzymes_cost or 0)) + Decimal(str(c.other_consumables_cost or 0))
        date_map[d_str]["saleable_kl"] += Decimal(str(c.saleable_kl or 0))

    results = []
    for d_str, data in sorted(date_map.items()):
        kl = data["saleable_kl"]
        var_per_kl = (data["var_cost"] / kl).quantize(Decimal("0.01")) if kl > Decimal("0") else None
        grain_per_kl = (data["grain_cost"] / kl).quantize(Decimal("0.01")) if kl > Decimal("0") else None
        util_per_kl = (data["util_cost"] / kl).quantize(Decimal("0.01")) if kl > Decimal("0") else None
        other_per_kl = (data["other_cost"] / kl).quantize(Decimal("0.01")) if kl > Decimal("0") else None

        results.append(CostTrendPoint(
            date=d_str,
            variable_cost_per_kl=var_per_kl,
            grain_cost_per_kl=grain_per_kl,
            utility_cost_per_kl=util_per_kl,
            other_cost_per_kl=other_per_kl,
            saleable_kl=kl
        ))
    return results

@router.get("/supplier-performance", response_model=List[SupplierPerformanceRow])
def get_supplier_performance(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.ANALYTICS_VIEW))
):
    query = db.query(GoodsReceipt).filter(GoodsReceipt.status.in_(["POSTED", "ACCEPTED", "ACCEPTED_WITH_DEVIATION", "REJECTED"]))
    if start_date:
        query = query.filter(GoodsReceipt.receipt_date >= datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc))
    if end_date:
        query = query.filter(GoodsReceipt.receipt_date <= datetime.combine(end_date, datetime.max.time()).replace(tzinfo=timezone.utc))

    receipts = query.all()

    # Aggregate by supplier
    suppliers_data = {}
    for r in receipts:
        s_id = r.supplier_id
        if s_id not in suppliers_data:
            suppliers_data[s_id] = {
                "supplier": r.supplier,
                "accepted_kg": Decimal("0"),
                "total_landed_amt": Decimal("0"),
                "rejected_kg": Decimal("0"),
                "count": 0
            }
        suppliers_data[s_id]["accepted_kg"] += Decimal(str(r.accepted_weight_kg or 0))
        suppliers_data[s_id]["total_landed_amt"] += Decimal(str(r.eligible_landed_amount or 0)) if r.status in ["POSTED", "ACCEPTED", "ACCEPTED_WITH_DEVIATION"] else Decimal("0")
        suppliers_data[s_id]["rejected_kg"] += Decimal(str(r.rejected_weight_kg or 0))
        suppliers_data[s_id]["count"] += 1

    results = []
    for s_id, s_info in suppliers_data.items():
        sup = s_info["supplier"]
        acc_kg = s_info["accepted_kg"]
        rej_kg = s_info["rejected_kg"]
        total_kg = acc_kg + rej_kg

        weighted_cost = (s_info["total_landed_amt"] / acc_kg).quantize(Decimal("0.0001")) if acc_kg > Decimal("0") else Decimal("0.0000")
        rej_pct = (rej_kg / total_kg * Decimal("100")).quantize(Decimal("0.01")) if total_kg > Decimal("0") else Decimal("0.00")

        results.append(SupplierPerformanceRow(
            supplier_id=s_id,
            supplier_code=sup.code if sup else "UNKNOWN",
            supplier_name=sup.name if sup else "Unknown Supplier",
            accepted_quantity_mt=(acc_kg / Decimal("1000")).quantize(Decimal("0.001")),
            weighted_landed_cost_per_kg=weighted_cost,
            receipts_count=s_info["count"],
            rejected_quantity_mt=(rej_kg / Decimal("1000")).quantize(Decimal("0.001")),
            rejection_rate_pct=rej_pct
        ))

    return sorted(results, key=lambda x: x.accepted_quantity_mt, reverse=True)

@router.get("/utility-intensity", response_model=List[UtilityIntensityPoint])
def get_utility_intensity_trends(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.ANALYTICS_VIEW))
):
    if not end_date:
        end_date = datetime.now(timezone.utc).date()
    if not start_date:
        start_date = end_date - timedelta(days=30)

    calcs = db.query(CostCalculation).filter(
        CostCalculation.calculation_date >= start_date,
        CostCalculation.calculation_date <= end_date
    ).order_by(CostCalculation.calculation_date.asc()).all()

    results = []
    for c in calcs:
        results.append(UtilityIntensityPoint(
            date=c.calculation_date.isoformat(),
            steam_kg_per_kl=c.steam_kg_per_kl,
            power_kwh_per_kl=c.power_kwh_per_kl,
            water_m3_per_kl=c.water_m3_per_kl
        ))
    return results

@router.get("/export")
def export_analytics_data(
    format: str = Query("xlsx", pattern="^(xlsx|csv)$"),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission(PermissionEnum.ANALYTICS_EXPORT))
):
    query = db.query(CostCalculation)
    if start_date:
        query = query.filter(CostCalculation.calculation_date >= start_date)
    if end_date:
        query = query.filter(CostCalculation.calculation_date <= end_date)

    calcs = query.order_by(CostCalculation.calculation_date.desc()).all()
    rows = []
    for c in calcs:
        rows.append({
            "Date": c.calculation_date.isoformat(),
            "Formula Version": c.formula_version,
            "Saleable KL": str(c.saleable_kl),
            "Saleable KLAA": str(c.saleable_klaa) if c.saleable_klaa else None,
            "Grain Cost (INR)": str(c.grain_cost),
            "Utility Cost (INR)": str(c.utility_cost),
            "Variable Mfg Cost (INR)": str(c.variable_manufacturing_cost),
            "Cost per KL (INR)": str(c.cost_per_kl) if c.cost_per_kl else None,
            "Cost per KLAA (INR)": str(c.cost_per_klaa) if c.cost_per_klaa else None,
            "Grain Intensity (kg/KL)": str(c.grain_kg_per_kl) if c.grain_kg_per_kl else None,
            "Steam Intensity (kg/KL)": str(c.steam_kg_per_kl) if c.steam_kg_per_kl else None,
            "Power Intensity (kWh/KL)": str(c.power_kwh_per_kl) if c.power_kwh_per_kl else None,
            "Status": c.completeness_status
        })

    df = pd.DataFrame(rows)

    if format == "csv":
        csv_data = df.to_csv(index=False)
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=grainpulse_costing_report_{datetime.now().strftime('%Y%m%d')}.csv"}
        )
    else:
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Costing Summary")
        output.seek(0)
        return Response(
            content=output.getvalue(),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename=grainpulse_costing_report_{datetime.now().strftime('%Y%m%d')}.xlsx"}
        )
