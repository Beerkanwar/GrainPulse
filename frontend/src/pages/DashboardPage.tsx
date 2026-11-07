import React, { useEffect, useState } from 'react';
import { apiRequest } from '@/api/client';
import { MetricCard } from '@/components/common/MetricCard';
import { StatusBadge } from '@/components/common/StatusBadge';
import { useAuth } from '@/context/AuthContext';
import { num, formatNumber, formatCurrency, formatPercentage } from '@/utils/formatters';
import {
  Wheat,
  Factory,
  Flame,
  Droplets,
  DollarSign,
  TrendingDown,
  Warehouse,
  AlertCircle,
  BarChart3,
  CheckCircle2,
  RefreshCw,
} from 'lucide-react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  AreaChart,
  Area,
} from 'recharts';

interface ExecutiveSummary {
  total_grain_received_mt: number;
  total_grain_consumed_mt: number;
  total_ethanol_produced_kl: number;
  total_saleable_kl: number;
  total_saleable_klaa: number | null;
  average_grain_intensity_kg_per_kl: number | null;
  average_grain_intensity_kg_per_klaa: number | null;
  average_cost_per_kl: number | null;
  average_cost_per_klaa: number | null;
  total_variable_manufacturing_cost: number;
  total_available_inventory_mt: number;
  current_mwa_cost_per_kg: number;
  completeness_badge: string;
  active_exceptions_count: number;
}

interface CostTrendPoint {
  date: string;
  variable_cost_per_kl: number | null;
  grain_cost_per_kl: number | null;
  utility_cost_per_kl: number | null;
  other_cost_per_kl: number | null;
  saleable_kl: number;
}

interface SupplierRow {
  supplier_id: string;
  supplier_code: string;
  supplier_name: string;
  accepted_quantity_mt: number;
  weighted_landed_cost_per_kg: number;
  receipts_count: number;
  rejected_quantity_mt: number;
  rejection_rate_pct: number;
}

function getDatesForPeriod(period: string): { start_date: string; end_date: string } {
  const end = new Date();
  const start = new Date();
  if (period === 'current_month') {
    start.setDate(1);
  } else if (period === 'last_60_days') {
    start.setDate(end.getDate() - 60);
  } else if (period === 'prev_month_locked') {
    start.setMonth(start.getMonth() - 1, 1);
    end.setDate(0);
  } else {
    // default last_30_days
    start.setDate(end.getDate() - 30);
  }
  return {
    start_date: start.toISOString().slice(0, 10),
    end_date: end.toISOString().slice(0, 10),
  };
}

export const DashboardPage: React.FC = () => {
  const [summary, setSummary] = useState<ExecutiveSummary | null>(null);
  const [trends, setTrends] = useState<CostTrendPoint[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const { selectedPeriod } = useAuth();

  const fetchData = async () => {
    try {
      setLoading(true);
      setError(null);
      const { start_date, end_date } = getDatesForPeriod(selectedPeriod);
      const queryParams = `?start_date=${start_date}&end_date=${end_date}`;

      const [sumData, trendData, supData] = await Promise.all([
        apiRequest<ExecutiveSummary>(`/analytics/summary${queryParams}`),
        apiRequest<CostTrendPoint[]>(`/analytics/cost-trends${queryParams}`),
        apiRequest<SupplierRow[]>(`/analytics/supplier-performance${queryParams}`),
      ]);
      setSummary(sumData);
      setTrends(trendData);
      setSuppliers(supData);
    } catch (err: any) {
      console.error('Failed to load dashboard data', err);
      setError(err.message || 'Failed to connect to analytics service');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [selectedPeriod]);

  if (loading && !summary) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="text-center">
          <div className="w-8 h-8 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin mx-auto mb-3"></div>
          <p className="text-sm text-slate-500">Loading plant operating intelligence...</p>
        </div>
      </div>
    );
  }

  if (error || !summary) {
    return (
      <div className="p-8 max-w-xl mx-auto my-12 bg-white rounded-2xl border border-rose-200 shadow-sm text-center">
        <div className="w-12 h-12 rounded-full bg-rose-50 text-rose-500 flex items-center justify-center mx-auto mb-3">
          <AlertCircle className="w-6 h-6" />
        </div>
        <h3 className="text-base font-bold text-slate-900">Dashboard Intelligence Unavailable</h3>
        <p className="text-xs text-slate-500 mt-1 mb-4">{error || 'No plant summary data available for this period.'}</p>
        <button
          onClick={fetchData}
          className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold rounded-xl transition-all shadow-xs"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Retry Connection</span>
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Banner / Status Overview */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">Plant Performance Overview</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Real-time procurement, production yield, and variable manufacturing cost metrics
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="text-right">
            <span className="block text-[11px] font-semibold text-slate-400 uppercase">Data Status</span>
            <StatusBadge status={summary.completeness_badge} />
          </div>

          {summary.active_exceptions_count > 0 && (
            <div className="flex items-center gap-1.5 px-3 py-1.5 bg-amber-50 border border-amber-200 rounded-lg text-amber-800 text-xs font-medium">
              <AlertCircle className="w-4 h-4 text-amber-600" />
              <span>{summary.active_exceptions_count} Pending Approvals</span>
            </div>
          )}
        </div>
      </div>

      {/* KPI Cards Row 1: Core Physical Production & Inventory */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Grain Received"
          value={formatNumber(summary.total_grain_received_mt, 1)}
          unit="MT"
          subtitle="Accepted net weighment"
          icon={Wheat}
          badge="QC Released"
        />
        <MetricCard
          title="Grain Consumed"
          value={formatNumber(summary.total_grain_consumed_mt, 1)}
          unit="MT"
          subtitle="Posted issue to production"
          icon={Factory}
        />
        <MetricCard
          title="Saleable Ethanol"
          value={formatNumber(summary.total_saleable_kl, 1)}
          unit="KL"
          subtitle={`KLAA: ${summary.total_saleable_klaa ? formatNumber(summary.total_saleable_klaa, 1) : '—'}`}
          icon={Droplets}
          badge="Fuel Grade"
          badgeColor="emerald"
        />
        <MetricCard
          title="Available Inventory"
          value={formatNumber(summary.total_available_inventory_mt, 1)}
          unit="MT"
          subtitle={`MWA: ${formatCurrency(summary.current_mwa_cost_per_kg, 2)}/kg`}
          icon={Warehouse}
          badge="Silos 1 & 2"
          badgeColor="indigo"
        />
      </div>

      {/* KPI Cards Row 2: Financial Unit Costs & Intensities */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Variable Cost / KL"
          value={summary.average_cost_per_kl ? formatCurrency(summary.average_cost_per_kl, 2) : '—'}
          unit="/ KL"
          subtitle="Direct materials + utilities"
          icon={DollarSign}
          badge="Core KPI"
          badgeColor="emerald"
        />
        <MetricCard
          title="Variable Cost / KLAA"
          value={summary.average_cost_per_klaa ? formatCurrency(summary.average_cost_per_klaa, 2) : '—'}
          unit="/ KLAA"
          subtitle="Absolute alcohol basis"
          icon={TrendingDown}
        />
        <MetricCard
          title="Grain Intensity"
          value={summary.average_grain_intensity_kg_per_kl ? formatNumber(summary.average_grain_intensity_kg_per_kl, 1) : '—'}
          unit="kg / KL"
          subtitle={`${summary.average_grain_intensity_kg_per_klaa ? formatNumber(summary.average_grain_intensity_kg_per_klaa, 1) : '—'} kg/KLAA`}
          icon={BarChart3}
        />
        <MetricCard
          title="Total Variable Cost"
          value={`₹${(num(summary.total_variable_manufacturing_cost) / 10000000).toFixed(2)} Cr`}
          unit="INR"
          subtitle="Reporting period total"
          icon={CheckCircle2}
        />
      </div>

      {/* Middle Section: Cost Trends Chart */}
      <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-6">
          <div>
            <h2 className="text-base font-bold text-slate-900 tracking-tight">
              Variable Manufacturing Cost Trend (₹ / KL)
            </h2>
            <p className="text-xs text-slate-500">
              Daily unit cost breakdown across direct grain, utilities, and process enzymes
            </p>
          </div>
          <div className="text-xs font-mono text-slate-400">
            Formula Version: GP-FORMULA-v1.0
          </div>
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={trends} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="colorCost" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10b981" stopOpacity={0.2} />
                  <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
              <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748b' }} />
              <YAxis tick={{ fontSize: 11, fill: '#64748b' }} domain={['dataMin - 2000', 'dataMax + 2000']} />
              <Tooltip
                formatter={(val: any) => [`₹${Number(val).toLocaleString()}`, 'Cost / KL']}
                contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', borderRadius: '8px', color: '#fff', fontSize: '12px' }}
              />
              <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '10px' }} />
              <Area type="monotone" dataKey="variable_cost_per_kl" stroke="#059669" fillOpacity={1} fill="url(#colorCost)" name="Total Variable Cost / KL" strokeWidth={2} />
              <Line type="monotone" dataKey="grain_cost_per_kl" stroke="#d97706" strokeWidth={1.5} name="Grain Cost / KL" dot={false} />
              <Line type="monotone" dataKey="utility_cost_per_kl" stroke="#2563eb" strokeWidth={1.5} name="Utility Cost / KL" dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Bottom Section: Top Suppliers Performance Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900 tracking-tight">Supplier Performance Analysis</h2>
            <p className="text-xs text-slate-500">
              Procurement volume, weighted landed cost, and quality rejection metrics
            </p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Supplier</th>
                <th className="py-3 px-4">Code</th>
                <th className="py-3 px-4 text-right">Accepted (MT)</th>
                <th className="py-3 px-4 text-right">Weighted Landed Cost (₹/kg)</th>
                <th className="py-3 px-4 text-right">Receipts</th>
                <th className="py-3 px-4 text-right">Rejection Rate</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {suppliers.slice(0, 5).map((sup) => (
                <tr key={sup.supplier_id} className="hover:bg-slate-50/70 transition-colors">
                  <td className="py-3 px-4 font-medium text-slate-800">{sup.supplier_name}</td>
                  <td className="py-3 px-4 font-mono text-slate-500">{sup.supplier_code}</td>
                  <td className="py-3 px-4 text-right font-mono font-semibold text-slate-800">
                    {formatNumber(sup.accepted_quantity_mt, 1)}
                  </td>
                  <td className="py-3 px-4 text-right font-mono font-semibold text-emerald-700">
                    {formatCurrency(sup.weighted_landed_cost_per_kg, 4)}
                  </td>
                  <td className="py-3 px-4 text-right font-mono text-slate-600">{sup.receipts_count}</td>
                  <td className="py-3 px-4 text-right">
                    <span
                      className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                        num(sup.rejection_rate_pct) === 0
                          ? 'bg-emerald-50 text-emerald-700'
                          : 'bg-amber-50 text-amber-700'
                      }`}
                    >
                      {formatPercentage(sup.rejection_rate_pct, 2)}
                    </span>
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

