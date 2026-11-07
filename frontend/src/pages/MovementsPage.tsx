import React, { useEffect, useState } from 'react';
import { apiRequest } from '@/api/client';
import { StatusBadge } from '@/components/common/StatusBadge';
import { History, Search, Filter, ArrowUpRight, ArrowDownLeft, RefreshCcw } from 'lucide-react';
import { Link } from 'react-router-dom';
import { num, formatNumber, formatCurrency, formatDate } from '@/utils/formatters';

interface StockMovement {
  id: string;
  movement_number: string;
  movement_type: string;
  grain_type_name: string;
  lot_id?: string;
  quantity_kg: number;
  unit_cost: number;
  total_cost: number;
  reference_type?: string;
  reference_id?: string;
  posted_at: string;
  posted_by: string;
  reason?: string;
}

export const MovementsPage: React.FC = () => {
  const [movements, setMovements] = useState<StockMovement[]>([]);
  const [loading, setLoading] = useState(true);
  const [typeFilter, setTypeFilter] = useState('');
  const [search, setSearch] = useState('');

  const loadMovements = async () => {
    try {
      setLoading(true);
      const data = await apiRequest<StockMovement[]>('/inventory/movements');
      setMovements(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMovements();
  }, []);

  const filtered = movements.filter((m) => {
    const matchesSearch =
      m.movement_number.toLowerCase().includes(search.toLowerCase()) ||
      (m.reference_id && m.reference_id.toLowerCase().includes(search.toLowerCase())) ||
      (m.reason && m.reason.toLowerCase().includes(search.toLowerCase()));
    const matchesType = typeFilter ? m.movement_type === typeFilter : true;
    return matchesSearch && matchesType;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">Stock Movements Ledger</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Immutable, audit-compliant transaction history of all receipts, issues, and adjustments
          </p>
        </div>

        <Link
          to="/inventory"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold transition-colors"
        >
          <span>Back to Balances & Lots</span>
        </Link>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-col sm:flex-row items-center gap-3 bg-white p-4 rounded-xl border border-slate-200">
        <div className="relative flex-1 w-full">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by movement #, reference GRN/Run ID, reason..."
            className="w-full bg-slate-50 border border-slate-200 rounded-lg pl-9 pr-4 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500"
          />
        </div>

        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-emerald-500 w-full sm:w-auto"
        >
          <option value="">All Movement Types</option>
          <option value="RECEIPT_ACCEPTED">Receipt Inward (RECEIPT_ACCEPTED)</option>
          <option value="ISSUE_PRODUCTION">Production Issue (ISSUE_PRODUCTION)</option>
          <option value="ADJUSTMENT_GAIN">Adjustment Gain</option>
          <option value="REVERSAL">Reversal</option>
        </select>
      </div>

      {/* Movements Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Movement #</th>
                <th className="py-3 px-4">Timestamp</th>
                <th className="py-3 px-4">Type</th>
                <th className="py-3 px-4">Reference</th>
                <th className="py-3 px-4 text-right">Quantity (kg)</th>
                <th className="py-3 px-4 text-right">Valuation Rate</th>
                <th className="py-3 px-4 text-right">Total Cost (₹)</th>
                <th className="py-3 px-4">Posted By</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((m) => {
                const isIncoming = m.movement_type === 'RECEIPT_ACCEPTED' || m.movement_type === 'ADJUSTMENT_GAIN';
                return (
                  <tr key={m.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 px-4 font-mono font-medium text-slate-900">{m.movement_number}</td>
                    <td className="py-3 px-4 text-slate-500 font-mono text-[11px]">
                      {formatDate(m.posted_at, true)}
                    </td>
                    <td className="py-3 px-4">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-semibold ${
                          isIncoming
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                            : 'bg-amber-50 text-amber-700 border border-amber-200'
                        }`}
                      >
                        {isIncoming ? <ArrowDownLeft className="w-3 h-3" /> : <ArrowUpRight className="w-3 h-3" />}
                        <span>{m.movement_type}</span>
                      </span>
                    </td>
                    <td className="py-3 px-4 font-mono text-slate-700">
                      <div>{m.reference_id || '—'}</div>
                      <div className="text-[10px] text-slate-400 truncate max-w-xs">{m.reason}</div>
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-semibold text-slate-900">
                      {isIncoming ? '+' : '-'} {formatNumber(m.quantity_kg, 0)} kg
                    </td>
                    <td className="py-3 px-4 text-right font-mono text-slate-600">
                      {formatCurrency(m.unit_cost, 4)}
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-semibold text-emerald-700">
                      {formatCurrency(m.total_cost, 2)}
                    </td>
                    <td className="py-3 px-4 text-slate-600">{m.posted_by}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

