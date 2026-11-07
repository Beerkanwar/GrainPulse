import React, { useEffect, useState } from 'react';
import { apiRequest } from '@/api/client';
import { MetricCard } from '@/components/common/MetricCard';
import { Modal } from '@/components/common/Modal';
import { useAuth } from '@/context/AuthContext';
import { num, formatNumber, formatCurrency, formatDate } from '@/utils/formatters';
import {
  Gauge,
  Flame,
  Zap,
  Droplets,
  Plus,
  Calendar,
  Clock,
  DollarSign,
  Scale,
} from 'lucide-react';

interface UtilityMeter {
  id: string;
  meter_code: string;
  meter_name: string;
  utility_type: string;
  uom: string;
  location?: string;
  is_active: boolean;
}

interface UtilityReading {
  id: string;
  meter_code: string;
  meter_name: string;
  utility_type: string;
  reading_date: string;
  quantity: number;
  uom: string;
  tariff_rate: number;
  total_cost: number;
  allocation_method: string;
  status: string;
}

interface UtilityTariff {
  id: string;
  utility_type: string;
  rate: number;
  uom: string;
  effective_from: string;
}

export const UtilitiesPage: React.FC = () => {
  const [meters, setMeters] = useState<UtilityMeter[]>([]);
  const [readings, setReadings] = useState<UtilityReading[]>([]);
  const [tariffs, setTariffs] = useState<UtilityTariff[]>([]);
  const [loading, setLoading] = useState(true);

  const [isRecordOpen, setIsRecordOpen] = useState(false);
  const [meterId, setMeterId] = useState('');
  const [readingDate, setReadingDate] = useState(new Date().toISOString().split('T')[0]);
  const [directQuantity, setDirectQuantity] = useState('');
  const [startReading, setStartReading] = useState('');
  const [endReading, setEndReading] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const { hasAnyRole } = useAuth();
  const canRecord = hasAnyRole(['Administrator', 'Utilities Operator']);

  const loadData = async () => {
    try {
      setLoading(true);
      const [mtrs, rds, trfs] = await Promise.all([
        apiRequest<UtilityMeter[]>('/utilities/meters'),
        apiRequest<UtilityReading[]>('/utilities/readings'),
        apiRequest<UtilityTariff[]>('/utilities/tariffs'),
      ]);
      setMeters(mtrs);
      setReadings(rds);
      setTariffs(trfs);
      if (mtrs.length > 0) setMeterId(mtrs[0].id);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRecordReading = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSubmitting(true);
      await apiRequest('/utilities/readings', {
        method: 'POST',
        body: JSON.stringify({
          meter_id: meterId,
          reading_date: readingDate,
          direct_quantity: directQuantity ? Number(directQuantity) : undefined,
          start_reading: startReading ? Number(startReading) : undefined,
          end_reading: endReading ? Number(endReading) : undefined,
          allocation_method: 'DIRECT_METER',
          source_type: 'MANUAL',
        }),
      });
      setIsRecordOpen(false);
      setDirectQuantity('');
      setStartReading('');
      setEndReading('');
      loadData();
    } catch (err: any) {
      alert(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const getMeterIcon = (type: string) => {
    if (type === 'STEAM') return Flame;
    if (type.includes('ELECTRICITY')) return Zap;
    return Droplets;
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">Utilities & Co-Generation Energy</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Process steam, captive power cogeneration, grid electricity, and water readings with approved tariffs
          </p>
        </div>

        {canRecord && (
          <button
            onClick={() => setIsRecordOpen(true)}
            className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-xs font-semibold shadow-xs transition-colors"
          >
            <Plus className="w-4 h-4" />
            <span>Record Meter Reading</span>
          </button>
        )}
      </div>

      {/* Meter Registry Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {meters.map((m) => {
          const Icon = getMeterIcon(m.utility_type);
          const trf = tariffs.find((t) => t.utility_type === m.utility_type);
          return (
            <div key={m.id} className="bg-white p-5 rounded-xl border border-slate-200 shadow-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-mono font-semibold text-slate-500">{m.meter_code}</span>
                <div className="p-1.5 bg-slate-50 rounded-md text-emerald-600 border border-slate-100">
                  <Icon className="w-4 h-4" />
                </div>
              </div>

              <div>
                <span className="text-sm font-bold text-slate-900 block truncate">{m.meter_name}</span>
                <span className="text-xs text-slate-400 font-mono">UOM: {m.uom}</span>
              </div>

              <div className="pt-2 border-t border-slate-100 text-xs flex justify-between items-center text-slate-600">
                <span>Approved Tariff:</span>
                <span className="font-mono font-bold text-emerald-700">
                  {trf ? `${formatCurrency(trf.rate, 2)} / ${trf.uom}` : '—'}
                </span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Consumption Readings Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900 tracking-tight">Recent Utility Consumption Records</h2>
            <p className="text-xs text-slate-500">
              Meter readings and allocated manufacturing energy costs
            </p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Date</th>
                <th className="py-3 px-4">Meter</th>
                <th className="py-3 px-4">Utility Type</th>
                <th className="py-3 px-4 text-right">Quantity Consumed</th>
                <th className="py-3 px-4 text-right">Effective Tariff</th>
                <th className="py-3 px-4 text-right">Total Utility Cost (₹)</th>
                <th className="py-3 px-4">Allocation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {readings.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/70 transition-colors">
                  <td className="py-3 px-4 text-slate-600 font-mono font-medium">{formatDate(r.reading_date)}</td>
                  <td className="py-3 px-4">
                    <span className="font-semibold text-slate-900">{r.meter_name}</span>
                    <span className="block text-[10px] text-slate-400 font-mono">{r.meter_code}</span>
                  </td>
                  <td className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-slate-100 text-slate-700">
                      {r.utility_type}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                    {formatNumber(r.quantity, 2)} {r.uom}
                  </td>
                  <td className="py-3 px-4 text-right font-mono text-slate-600">
                    {formatCurrency(r.tariff_rate, 2)} / {r.uom}
                  </td>
                  <td className="py-3 px-4 text-right font-mono font-bold text-emerald-700">
                    {formatCurrency(r.total_cost, 2)}
                  </td>
                  <td className="py-3 px-4 text-slate-500 text-[11px]">
                    {r.allocation_method}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Record Reading Modal */}
      <Modal
        isOpen={isRecordOpen}
        onClose={() => setIsRecordOpen(false)}
        title="Record Utility Meter Reading"
      >
        <form onSubmit={handleRecordReading} className="space-y-4 text-xs">
          <div>
            <label className="block text-slate-600 mb-1">Meter *</label>
            <select
              value={meterId}
              onChange={(e) => setMeterId(e.target.value)}
              required
              className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 text-slate-800"
            >
              {meters.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.meter_name} ({m.meter_code}) &bull; {m.uom}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-slate-600 mb-1">Reading Date *</label>
            <input
              type="date"
              value={readingDate}
              onChange={(e) => setReadingDate(e.target.value)}
              required
              className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-mono"
            />
          </div>

          <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl space-y-2">
            <span className="font-semibold text-slate-800 block">Meter Cumulative Counter (Optional)</span>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-slate-600 mb-1">Start Reading</label>
                <input
                  type="number"
                  step="0.001"
                  value={startReading}
                  onChange={(e) => setStartReading(e.target.value)}
                  placeholder="e.g. 102400"
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">End Reading</label>
                <input
                  type="number"
                  step="0.001"
                  value={endReading}
                  onChange={(e) => setEndReading(e.target.value)}
                  placeholder="e.g. 102495"
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>
            </div>

            {startReading && endReading && num(endReading) >= num(startReading) && (
              <div className="text-[11px] text-emerald-700 bg-emerald-50/80 p-2 rounded-lg border border-emerald-200 font-medium flex justify-between items-center">
                <span>Calculated Meter Consumption:</span>
                <span className="font-mono font-bold">
                  {(num(endReading) - num(startReading)).toFixed(3)} {meters.find(m => m.id === meterId)?.uom || 'Units'}
                </span>
              </div>
            )}
          </div>

          <div>
            <label className="block text-slate-600 mb-1">Or Direct Net Consumption Quantity</label>
            <input
              type="number"
              step="0.001"
              value={directQuantity}
              onChange={(e) => setDirectQuantity(e.target.value)}
              placeholder="e.g. 95.5"
              className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-mono"
            />
            <span className="text-[10px] text-slate-400 mt-1 block">
              Enter direct consumption or use the cumulative meter counter above.
            </span>
          </div>

          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsRecordOpen(false)}
              className="px-4 py-2 border border-slate-300 rounded-lg text-slate-600"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold rounded-lg shadow-xs"
            >
              {submitting ? 'Recording...' : 'Save Reading'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

