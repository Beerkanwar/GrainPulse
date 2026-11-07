import React, { useEffect, useState } from 'react';
import { apiRequest } from '@/api/client';
import { MetricCard } from '@/components/common/MetricCard';
import { StatusBadge } from '@/components/common/StatusBadge';
import { Warehouse, Boxes, Scale, ShieldCheck, History } from 'lucide-react';
import { Link } from 'react-router-dom';

interface StockBalance {
  id: string;
  grain_type_code: string;
  grain_type_name: string;
  location_code: string;
  location_name: string;
  available_quantity_kg: number;
  quarantine_quantity_kg: number;
  rejected_quantity_kg: number;
  moving_weighted_average_cost: number;
}

interface InventoryLot {
  id: string;
  lot_code: string;
  grain_type_name: string;
  initial_quantity_kg: number;
  current_quantity_kg: number;
  landed_cost_per_kg: number;
  status: string;
  created_at: string;
}

export const InventoryPage: React.FC = () => {
  const [balances, setBalances] = useState<StockBalance[]>([]);
  const [lots, setLots] = useState<InventoryLot[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        const [balData, lotData] = await Promise.all([
          apiRequest<StockBalance[]>('/inventory/balances'),
          apiRequest<InventoryLot[]>('/inventory/lots'),
        ]);
        setBalances(balData);
        setLots(lotData);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  const totalAvailableKg = balances.reduce((acc, b) => acc + Number(b.available_quantity_kg || 0), 0);
  const totalValuation = balances.reduce(
    (acc, b) => acc + Number(b.available_quantity_kg || 0) * Number(b.moving_weighted_average_cost || 0),
    0
  );
  const overallMwa = totalAvailableKg > 0 ? totalValuation / totalAvailableKg : 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">Grain Stock & Lot Inventory</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Silo-level stock balances, moving weighted average (MWA) valuation, and lot-wise traceability
          </p>
        </div>

        <Link
          to="/inventory/movements"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold transition-colors"
        >
          <History className="w-4 h-4 text-slate-500" />
          <span>View Stock Movement Ledger</span>
        </Link>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetricCard
          title="Total Available Stock"
          value={(totalAvailableKg / 1000).toLocaleString(undefined, { maximumFractionDigits: 1 })}
          unit="MT"
          subtitle={`${totalAvailableKg.toLocaleString()} kg`}
          icon={Warehouse}
          badge="In Silos"
          badgeColor="emerald"
        />
        <MetricCard
          title="Moving Weighted Average (MWA)"
          value={`₹${overallMwa.toFixed(4)}`}
          unit="/ kg"
          subtitle="Analytical Inventory Valuation"
          icon={Scale}
          badge="MWA Engine"
          badgeColor="indigo"
        />
        <MetricCard
          title="Total Inventory Value"
          value={`₹${(totalValuation / 10000000).toFixed(2)} Cr`}
          unit="INR"
          subtitle={`Across ${balances.length} storage locations`}
          icon={Boxes}
        />
      </div>

      {/* Silo Location Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {balances.map((b) => (
          <div key={b.id} className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <span className="text-sm font-bold text-slate-900">{b.location_name}</span>
                <span className="block text-[11px] text-slate-400 font-mono">Location Code: {b.location_code}</span>
              </div>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                {b.grain_type_name}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 pt-2 border-t border-slate-100 text-xs">
              <div>
                <span className="text-slate-400 block text-[11px]">Available Quantity</span>
                <span className="text-base font-bold font-mono text-slate-800">
                  {(b.available_quantity_kg / 1000).toFixed(3)} MT
                </span>
                <span className="block text-[10px] text-slate-500">{b.available_quantity_kg.toLocaleString()} kg</span>
              </div>

              <div>
                <span className="text-slate-400 block text-[11px]">Location MWA Cost</span>
                <span className="text-base font-bold font-mono text-emerald-700">
                  ₹{Number(b.moving_weighted_average_cost).toFixed(4)} / kg
                </span>
                <span className="block text-[10px] text-slate-500">
                  Value: ₹{((b.available_quantity_kg * b.moving_weighted_average_cost) / 100000).toFixed(2)} Lakhs
                </span>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Lots Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900 tracking-tight">Active Inventory Lots (Traceability)</h2>
            <p className="text-xs text-slate-500">
              Receipt-lot tracking preserving original supplier landed cost and remaining balance
            </p>
          </div>
          <span className="text-xs text-slate-400 font-mono">{lots.length} Lots Tracked</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Lot Code</th>
                <th className="py-3 px-4">Grain Type</th>
                <th className="py-3 px-4 text-right">Initial (MT)</th>
                <th className="py-3 px-4 text-right">Current Available</th>
                <th className="py-3 px-4 text-right">Original Landed ₹/kg</th>
                <th className="py-3 px-4 text-center">Status</th>
                <th className="py-3 px-4">Created Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {lots.map((l) => (
                <tr key={l.id} className="hover:bg-slate-50/70 transition-colors">
                  <td className="py-3 px-4 font-mono font-medium text-slate-900">{l.lot_code}</td>
                  <td className="py-3 px-4 font-medium text-slate-700">{l.grain_type_name}</td>
                  <td className="py-3 px-4 text-right font-mono text-slate-600">
                    {(l.initial_quantity_kg / 1000).toFixed(3)} MT
                  </td>
                  <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                    {(l.current_quantity_kg / 1000).toFixed(3)} MT
                    <span className="block text-[10px] text-slate-400 font-normal">
                      {l.current_quantity_kg.toLocaleString()} kg
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right font-mono font-semibold text-emerald-700">
                    ₹{Number(l.landed_cost_per_kg).toFixed(4)}
                  </td>
                  <td className="py-3 px-4 text-center">
                    <StatusBadge status={l.status} size="sm" />
                  </td>
                  <td className="py-3 px-4 text-slate-500">
                    {new Date(l.created_at).toLocaleDateString('en-IN')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

