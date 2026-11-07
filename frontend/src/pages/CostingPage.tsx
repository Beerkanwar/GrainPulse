import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { apiRequest } from '@/api/client';
import { MetricCard } from '@/components/common/MetricCard';
import { StatusBadge } from '@/components/common/StatusBadge';
import { Modal } from '@/components/common/Modal';
import { useAuth } from '@/context/AuthContext';
import { num, formatNumber, formatCurrency, formatDate } from '@/utils/formatters';
import {
  Calculator,
  Download,
  Lock,
  Unlock,
  ShieldCheck,
  FileSpreadsheet,
  PieChart,
  DollarSign,
  TrendingUp,
  AlertCircle,
} from 'lucide-react';

interface CostCalculation {
  id: string;
  production_run_id: string;
  run_number?: string;
  calculation_date: string;
  formula_version: string;
  grain_cost: number;
  chemicals_cost: number;
  enzymes_cost: number;
  other_consumables_cost: number;
  direct_material_cost: number;
  steam_cost: number;
  electricity_cost: number;
  water_cost: number;
  boiler_fuel_cost: number;
  utility_cost: number;
  variable_manufacturing_cost: number;
  saleable_kl: number;
  saleable_klaa: number | null;
  cost_per_kl: number | null;
  cost_per_klaa: number | null;
  grain_kg_per_kl: number | null;
  grain_kg_per_klaa: number | null;
  steam_kg_per_kl: number | null;
  power_kwh_per_kl: number | null;
  water_m3_per_kl: number | null;
  completeness_status: string;
  missing_inputs_reason?: string;
}

interface PeriodLock {
  id: string;
  period_start: string;
  period_end: string;
  period_name: string;
  status: string;
  locked_by: string;
  locked_at: string;
}

export const CostingPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const runIdParam = searchParams.get('run_id');

  const [runs, setRuns] = useState<any[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<string>(runIdParam || '');
  const [costData, setCostData] = useState<CostCalculation | null>(null);
  const [periodLocks, setPeriodLocks] = useState<PeriodLock[]>([]);
  const [loading, setLoading] = useState(true);

  // Period Lock modal
  const [isLockModalOpen, setIsLockModalOpen] = useState(false);
  const [lockName, setLockName] = useState('');
  const [lockStart, setLockStart] = useState('');
  const [lockEnd, setLockEnd] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const { hasRole } = useAuth();
  const isFinance = hasRole('Finance Manager') || hasRole('Administrator');

  const loadInitialData = async () => {
    try {
      setLoading(true);
      const [allRuns, locks] = await Promise.all([
        apiRequest<any[]>('/production-runs'),
        apiRequest<PeriodLock[]>('/costing/period-locks'),
      ]);
      setRuns(allRuns);
      setPeriodLocks(locks);

      const targetId = runIdParam || (allRuns.length > 0 ? allRuns[0].id : '');
      setSelectedRunId(targetId);

      if (targetId) {
        const cData = await apiRequest<CostCalculation>(`/costing/runs/${targetId}`);
        setCostData(cData);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInitialData();
  }, [runIdParam]);

  const handleSelectRun = async (id: string) => {
    setSelectedRunId(id);
    try {
      setLoading(true);
      const cData = await apiRequest<CostCalculation>(`/costing/runs/${id}`);
      setCostData(cData);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleExport = async (format: 'xlsx' | 'csv') => {
    try {
      const token = localStorage.getItem('grainpulse_token');
      const response = await fetch(`/api/v1/analytics/export?format=${format}`, {
        headers: {
          ...(token ? { Authorization: `Bearer ${token}` } : {})
        }
      });
      if (!response.ok) {
        throw new Error(`Export failed with HTTP ${response.status}`);
      }
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `grainpulse_costing_report_${new Date().toISOString().slice(0, 10)}.${format}`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err: any) {
      alert(`Export failed: ${err.message}`);
    }
  };

  const handleLockPeriod = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSubmitting(true);
      await apiRequest('/costing/period-locks', {
        method: 'POST',
        body: JSON.stringify({
          period_start: lockStart,
          period_end: lockEnd,
          period_name: lockName,
        }),
      });
      setIsLockModalOpen(false);
      loadInitialData();
    } catch (err: any) {
      alert(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading && !costData) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="w-8 h-8 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">Distillery Costing & Profitability Engine</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Strict high-precision Decimal financial costing per saleable KL and KLAA
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => handleExport('xlsx')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold transition-colors"
          >
            <FileSpreadsheet className="w-4 h-4 text-emerald-600" />
            <span>Export Excel (.xlsx)</span>
          </button>

          {isFinance && (
            <button
              onClick={() => setIsLockModalOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 rounded-lg text-xs font-semibold transition-colors"
            >
              <Lock className="w-4 h-4 text-indigo-600" />
              <span>Lock Financial Period</span>
            </button>
          )}
        </div>
      </div>

      {/* Select Production Run */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 flex flex-col sm:flex-row items-center gap-3">
        <label className="text-xs font-semibold text-slate-700 whitespace-nowrap">Select Production Shift Run:</label>
        <select
          value={selectedRunId}
          onChange={(e) => handleSelectRun(e.target.value)}
          className="flex-1 bg-slate-50 border border-slate-200 rounded-lg p-2 text-xs font-mono font-medium text-slate-900"
        >
          {runs.map((r) => (
            <option key={r.id} value={r.id}>
              {r.run_number} &bull; {r.production_date} (Shift {r.shift_code}) &bull; Output: {r.outputs[0]?.saleable_kl} KL
            </option>
          ))}
        </select>

        {costData && (
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium text-slate-400">Status:</span>
            <StatusBadge status={costData.completeness_status} />
          </div>
        )}
      </div>

      {costData && (
        <>
          {/* Top Key Unit Cost Metrics */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <MetricCard
              title="Variable Cost / KL"
              value={costData.cost_per_kl ? formatCurrency(costData.cost_per_kl, 2) : '—'}
              unit="/ KL Product"
              subtitle={`Saleable Volume: ${formatNumber(costData.saleable_kl, 2)} KL`}
              icon={DollarSign}
              badge="Primary Metric"
              badgeColor="emerald"
            />
            <MetricCard
              title="Variable Cost / KLAA"
              value={costData.cost_per_klaa ? formatCurrency(costData.cost_per_klaa, 2) : '—'}
              unit="/ KLAA"
              subtitle={`KLAA: ${costData.saleable_klaa ? formatNumber(costData.saleable_klaa, 2) : '—'}`}
              icon={TrendingUp}
              badge="100% Alcohol"
              badgeColor="indigo"
            />
            <MetricCard
              title="Specific Grain Intensity"
              value={costData.grain_kg_per_kl ? formatNumber(costData.grain_kg_per_kl, 1) : '—'}
              unit="kg grain / KL"
              subtitle={`${costData.grain_kg_per_klaa ? formatNumber(costData.grain_kg_per_klaa, 1) : '—'} kg / KLAA`}
              icon={Calculator}
            />
            <MetricCard
              title="Total Variable Mfg Cost"
              value={formatCurrency(costData.variable_manufacturing_cost, 2)}
              unit="INR"
              subtitle="Direct Material + Utilities"
              icon={ShieldCheck}
            />
          </div>

          {/* Missing Inputs Warning Banner */}
          {costData.missing_inputs_reason && (
            <div className="p-4 bg-amber-50 border border-amber-200 rounded-xl flex items-start gap-3 text-xs text-amber-800">
              <AlertCircle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
              <div>
                <span className="font-bold block">Incomplete / Provisional Costing Notice:</span>
                <span>{costData.missing_inputs_reason}</span>
              </div>
            </div>
          )}

          {/* Detailed Cost Breakdown Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Direct Materials Pool */}
            <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <div>
                  <h3 className="font-bold text-slate-900 text-sm">Direct Materials Cost Pool</h3>
                  <span className="text-xs text-slate-400">Feedstock & variable consumables</span>
                </div>
                <span className="font-mono font-bold text-emerald-700 text-base">
                  ₹{costData.direct_material_cost.toLocaleString()}
                </span>
              </div>

              <div className="space-y-2.5 text-xs">
                <div className="flex justify-between py-1.5 border-b border-slate-50">
                  <span className="text-slate-600 font-medium">Posted Grain Issue Cost (MWA)</span>
                  <span className="font-mono font-semibold text-slate-900">₹{costData.grain_cost.toLocaleString()}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-slate-50">
                  <span className="text-slate-600">Alpha / Gluco Amylase Enzymes</span>
                  <span className="font-mono text-slate-700">₹{costData.enzymes_cost.toLocaleString()}</span>
                </div>
                <div className="flex justify-between py-1.5 border-b border-slate-50">
                  <span className="text-slate-600">Process Chemicals & Antifoam</span>
                  <span className="font-mono text-slate-700">₹{costData.chemicals_cost.toLocaleString()}</span>
                </div>
                <div className="flex justify-between py-1.5">
                  <span className="text-slate-600">Active Dry Yeast & Nutrients</span>
                  <span className="font-mono text-slate-700">₹{costData.other_consumables_cost.toLocaleString()}</span>
                </div>
              </div>
            </div>

            {/* Utilities & Energy Pool */}
            <div className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <div>
                  <h3 className="font-bold text-slate-900 text-sm">Utilities & Process Energy Pool</h3>
                  <span className="text-xs text-slate-400">Approved tariff rates applied</span>
                </div>
                <span className="font-mono font-bold text-emerald-700 text-base">
                  ₹{costData.utility_cost.toLocaleString()}
                </span>
              </div>

              <div className="space-y-2.5 text-xs">
                <div className="flex justify-between py-1.5 border-b border-slate-50">
                  <div>
                    <span className="text-slate-600 font-medium block">Process Steam (Boiler)</span>
                    <span className="text-[10px] text-slate-400 font-mono">Intensity: {costData.steam_kg_per_kl ? `${formatNumber(costData.steam_kg_per_kl, 1)} kg/KL` : '—'}</span>
                  </div>
                  <span className="font-mono font-semibold text-slate-900">{formatCurrency(costData.steam_cost, 2)}</span>
                </div>

                <div className="flex justify-between py-1.5 border-b border-slate-50">
                  <div>
                    <span className="text-slate-600 font-medium block">Electricity (Captive Cogeneration / Grid Incomer)</span>
                    <span className="text-[10px] text-slate-400 font-mono">Intensity: {costData.power_kwh_per_kl ? `${formatNumber(costData.power_kwh_per_kl, 1)} kWh/KL` : '—'}</span>
                  </div>
                  <span className="font-mono font-semibold text-slate-900">{formatCurrency(costData.electricity_cost, 2)}</span>
                </div>

                <div className="flex justify-between py-1.5">
                  <div>
                    <span className="text-slate-600 font-medium block">Process Water</span>
                    <span className="text-[10px] text-slate-400 font-mono">Intensity: {costData.water_m3_per_kl ? `${formatNumber(costData.water_m3_per_kl, 2)} m³/KL` : '—'}</span>
                  </div>
                  <span className="font-mono font-semibold text-slate-900">{formatCurrency(costData.water_cost, 2)}</span>
                </div>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Locked Financial Periods Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900 tracking-tight">Period Lock & Governance History</h2>
            <p className="text-xs text-slate-500">
              Frozen financial accounting periods signed off by Finance Controller
            </p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Period Name</th>
                <th className="py-3 px-4">Start Date</th>
                <th className="py-3 px-4">End Date</th>
                <th className="py-3 px-4 text-center">Status</th>
                <th className="py-3 px-4">Locked By</th>
                <th className="py-3 px-4">Locked At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {periodLocks.map((lock) => (
                <tr key={lock.id} className="hover:bg-slate-50/70 transition-colors">
                  <td className="py-3 px-4 font-semibold text-slate-900">{lock.period_name}</td>
                  <td className="py-3 px-4 text-slate-600 font-mono">{lock.period_start}</td>
                  <td className="py-3 px-4 text-slate-600 font-mono">{lock.period_end}</td>
                  <td className="py-3 px-4 text-center">
                    <StatusBadge status={lock.status} size="sm" />
                  </td>
                  <td className="py-3 px-4 text-slate-700">{lock.locked_by}</td>
                  <td className="py-3 px-4 text-slate-500 font-mono text-[11px]">
                    {new Date(lock.locked_at).toLocaleString('en-IN')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Period Lock Modal */}
      <Modal
        isOpen={isLockModalOpen}
        onClose={() => setIsLockModalOpen(false)}
        title="Lock & Freeze Costing Period (Finance Approval)"
      >
        <form onSubmit={handleLockPeriod} className="space-y-4 text-xs">
          <div className="p-3 bg-indigo-50 border border-indigo-200 rounded-xl text-indigo-900 text-xs">
            <strong>Finance Controller Governance:</strong> Locking this period freezes all goods receipts, stock issues, and production runs within the date range. Any post-lock modifications require an audited formal reopen request.
          </div>

          <div>
            <label className="block text-slate-600 mb-1">Period Description *</label>
            <input
              type="text"
              placeholder="e.g. October 2026 Monthly Close"
              value={lockName}
              onChange={(e) => setLockName(e.target.value)}
              required
              className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-medium"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-slate-600 mb-1">Period Start Date *</label>
              <input
                type="date"
                value={lockStart}
                onChange={(e) => setLockStart(e.target.value)}
                required
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-mono"
              />
            </div>

            <div>
              <label className="block text-slate-600 mb-1">Period End Date *</label>
              <input
                type="date"
                value={lockEnd}
                onChange={(e) => setLockEnd(e.target.value)}
                required
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-mono"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsLockModalOpen(false)}
              className="px-4 py-2 border border-slate-300 rounded-lg text-slate-600"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white font-semibold rounded-lg shadow-xs"
            >
              {submitting ? 'Locking...' : 'Confirm & Freeze Period'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

