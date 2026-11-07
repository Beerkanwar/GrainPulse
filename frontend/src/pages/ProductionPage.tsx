import React, { useEffect, useState } from 'react';
import { apiRequest } from '@/api/client';
import { StatusBadge } from '@/components/common/StatusBadge';
import { Modal } from '@/components/common/Modal';
import { useAuth } from '@/context/AuthContext';
import { Link } from 'react-router-dom';
import { num, formatNumber, formatPercentage, formatDate } from '@/utils/formatters';
import {
  Factory,
  Plus,
  Search,
  CheckCircle2,
  Calendar,
  Clock,
  Droplets,
  Wheat,
  Calculator,
  ArrowRight,
} from 'lucide-react';

interface ProductionInput {
  id: string;
  input_type: string;
  grain_type_name?: string;
  item_name?: string;
  quantity: number;
  uom: string;
  unit_cost: number;
  total_cost: number;
}

interface ProductionOutput {
  id: string;
  product_name: string;
  standard_volume_l: number;
  saleable_standard_volume_l: number;
  saleable_kl: number;
  saleable_klaa: number | null;
  abv_percent: number | null;
}

interface ProductionRun {
  id: string;
  run_number: string;
  production_date: string;
  shift_code: string;
  start_time: string;
  end_time: string;
  product_name: string;
  status: string;
  supervisor_name: string;
  approved_by?: string;
  downtime_hours: number;
  inputs: ProductionInput[];
  outputs: ProductionOutput[];
  ddgs_quantity_kg?: number;
}

export const ProductionPage: React.FC = () => {
  const [runs, setRuns] = useState<ProductionRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [shiftFilter, setShiftFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  // Form state
  const [productionDate, setProductionDate] = useState(new Date().toISOString().split('T')[0]);
  const [shiftCode, setShiftCode] = useState('A');
  const [supervisorName, setSupervisorName] = useState('Vikram Yadav');
  const [downtimeHours, setDowntimeHours] = useState('0.0');
  const [grainQuantity, setGrainQuantity] = useState('32000');
  const [enzymeQuantity, setEnzymeQuantity] = useState('20');
  const [standardVolume, setStandardVolume] = useState('42000');
  const [saleableVolume, setSaleableVolume] = useState('41900');
  const [rejectedVolume, setRejectedVolume] = useState('100');
  const [abvPercent, setAbvPercent] = useState('99.6');
  const [ddgsQuantity, setDdgsQuantity] = useState('8500');

  // Master selections
  const [products, setProducts] = useState<any[]>([]);
  const [grainTypes, setGrainTypes] = useState<any[]>([]);
  const [availableLots, setAvailableLots] = useState<any[]>([]);
  const [selectedProductId, setSelectedProductId] = useState('');
  const [selectedGrainTypeId, setSelectedGrainTypeId] = useState('');
  const [selectedLotId, setSelectedLotId] = useState('');

  const { hasAnyRole } = useAuth();
  const canCreate = hasAnyRole(['Administrator', 'Production Supervisor']);
  const canApprove = hasAnyRole(['Administrator', 'Plant Head']);

  const loadRuns = async () => {
    try {
      setLoading(true);
      const data = await apiRequest<ProductionRun[]>('/production-runs');
      setRuns(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const openCreateModal = async () => {
    setIsCreateOpen(true);
    try {
      const [prods, grains, lots] = await Promise.all([
        apiRequest<any[]>('/masters/products?active_only=true'),
        apiRequest<any[]>('/masters/grain-types?active_only=true'),
        apiRequest<any[]>('/inventory/lots?status=AVAILABLE').catch(() => []),
      ]);
      setProducts(prods);
      setGrainTypes(grains);
      setAvailableLots(lots);
      if (prods.length > 0 && !selectedProductId) setSelectedProductId(prods[0].id);
      if (grains.length > 0 && !selectedGrainTypeId) setSelectedGrainTypeId(grains[0].id);
    } catch (err) {
      console.error('Failed to load masters for production run:', err);
    }
  };

  useEffect(() => {
    loadRuns();
  }, []);

  const handleCreateRun = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSubmitting(true);

      const start = new Date(`${productionDate}T06:00:00Z`);
      const end = new Date(`${productionDate}T14:00:00Z`);

      const stdVol = Number(standardVolume);
      const saleableVol = Number(saleableVolume);
      const rejVol = Number(rejectedVolume);

      const grainInput: any = {
        input_type: 'GRAIN',
        grain_type_id: selectedGrainTypeId,
        quantity: Number(grainQuantity),
        uom: 'KG',
      };
      if (selectedLotId && selectedLotId !== 'unallocated') {
        grainInput.lot_id = selectedLotId;
        grainInput.is_unallocated_lot = false;
      } else {
        grainInput.is_unallocated_lot = true;
      }

      await apiRequest('/production-runs', {
        method: 'POST',
        body: JSON.stringify({
          production_date: productionDate,
          shift_code: shiftCode,
          start_time: start.toISOString(),
          end_time: end.toISOString(),
          product_id: selectedProductId,
          supervisor_name: supervisorName,
          downtime_hours: Number(downtimeHours),
          inputs: [
            grainInput,
            {
              input_type: 'ENZYME',
              quantity: Number(enzymeQuantity),
              uom: 'KG',
            },
          ],
          outputs: [
            {
              product_id: selectedProductId,
              standard_volume_l: stdVol,
              saleable_standard_volume_l: saleableVol,
              rejected_standard_volume_l: rejVol,
              abv_percent: Number(abvPercent),
            },
          ],
          ddgs: {
            quantity_kg: Number(ddgsQuantity),
            moisture_pct: 10.0,
          },
        }),
      });

      setIsCreateOpen(false);
      loadRuns();
    } catch (err: any) {
      alert(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmitRun = async (id: string) => {
    try {
      await apiRequest(`/production-runs/${id}/submit`, { method: 'POST' });
      loadRuns();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleApproveRun = async (id: string) => {
    try {
      await apiRequest(`/production-runs/${id}/approve`, { method: 'POST' });
      loadRuns();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const filteredRuns = runs.filter((r) => {
    const matchesShift = shiftFilter ? r.shift_code === shiftFilter : true;
    const matchesStatus = statusFilter ? r.status === statusFilter : true;
    return matchesShift && matchesStatus;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">Production Runs & Shift Log</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Shift-wise feedstock consumption, standard output volume at 20°C, ABV%, and approval workflow
          </p>
        </div>

        {canCreate && (
          <button
            onClick={openCreateModal}
            className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-xs font-semibold shadow-xs transition-colors"
          >
            <Plus className="w-4 h-4" />
            <span>Record Production Run</span>
          </button>
        )}
      </div>

      {/* Filters Bar */}
      <div className="flex gap-3 bg-white p-4 rounded-xl border border-slate-200">
        <select
          value={shiftFilter}
          onChange={(e) => setShiftFilter(e.target.value)}
          className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-xs text-slate-700"
        >
          <option value="">All Shifts (A, B, C)</option>
          <option value="A">Shift A (06:00 - 14:00)</option>
          <option value="B">Shift B (14:00 - 22:00)</option>
          <option value="C">Shift C (22:00 - 06:00)</option>
        </select>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-xs text-slate-700"
        >
          <option value="">All Statuses</option>
          <option value="DRAFT">Draft</option>
          <option value="SUBMITTED">Submitted for Approval</option>
          <option value="APPROVED">Approved</option>
          <option value="COSTED">Costed</option>
        </select>
      </div>

      {/* Runs Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Run #</th>
                <th className="py-3 px-4">Date / Shift</th>
                <th className="py-3 px-4">Supervisor</th>
                <th className="py-3 px-4 text-right">Grain Issued</th>
                <th className="py-3 px-4 text-right">Saleable Output</th>
                <th className="py-3 px-4 text-right">Strength (ABV)</th>
                <th className="py-3 px-4 text-center">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredRuns.map((r) => {
                const grainInput = r.inputs.find((i) => i.input_type === 'GRAIN');
                const output = r.outputs[0];

                return (
                  <tr key={r.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 px-4 font-mono font-medium text-slate-900">{r.run_number}</td>
                    <td className="py-3 px-4">
                      <span className="font-semibold text-slate-800">{formatDate(r.production_date)}</span>
                      <span className="ml-2 px-1.5 py-0.5 rounded text-[10px] font-mono font-bold bg-slate-100 text-slate-700">
                        Shift {r.shift_code}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-slate-600">{r.supervisor_name}</td>
                    <td className="py-3 px-4 text-right font-mono font-semibold text-slate-900">
                      {grainInput ? `${(num(grainInput.quantity) / 1000).toFixed(3)} MT` : '—'}
                      {grainInput && (
                        <span className="block text-[10px] text-slate-400 font-normal">
                          {formatNumber(grainInput.quantity, 0)} kg
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-bold text-emerald-700">
                      {output ? `${formatNumber(output.saleable_kl, 2)} KL` : '—'}
                      {output && output.saleable_klaa && (
                        <span className="block text-[10px] text-slate-500 font-normal">
                          {formatNumber(output.saleable_klaa, 2)} KLAA
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-medium text-slate-700">
                      {output && output.abv_percent ? formatPercentage(output.abv_percent, 2) : '—'}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <StatusBadge status={r.status} size="sm" />
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        {r.status === 'DRAFT' && (
                          <button
                            onClick={() => handleSubmitRun(r.id)}
                            className="px-2.5 py-1 bg-amber-50 hover:bg-amber-100 text-amber-700 border border-amber-200 rounded text-[11px] font-medium"
                          >
                            Submit
                          </button>
                        )}
                        {r.status === 'SUBMITTED' && canApprove && (
                          <button
                            onClick={() => handleApproveRun(r.id)}
                            className="px-2.5 py-1 bg-emerald-600 hover:bg-emerald-500 text-white rounded text-[11px] font-semibold flex items-center gap-1"
                          >
                            <CheckCircle2 className="w-3 h-3" />
                            <span>Approve & Cost</span>
                          </button>
                        )}
                        {(r.status === 'APPROVED' || r.status === 'COSTED') && (
                          <Link
                            to={`/costing?run_id=${r.id}`}
                            className="px-2 py-1 text-emerald-700 hover:bg-emerald-50 rounded text-[11px] font-medium flex items-center gap-1"
                          >
                            <Calculator className="w-3 h-3" />
                            <span>Cost Breakdown</span>
                          </Link>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Record Run Modal */}
      <Modal
        isOpen={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
        title="Record Production Shift Run"
        maxWidth="3xl"
      >
        <form onSubmit={handleCreateRun} className="space-y-4 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-slate-600 mb-1">Production Date *</label>
              <input
                type="date"
                value={productionDate}
                onChange={(e) => setProductionDate(e.target.value)}
                required
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-mono"
              />
            </div>

            <div>
              <label className="block text-slate-600 mb-1">Shift *</label>
              <select
                value={shiftCode}
                onChange={(e) => setShiftCode(e.target.value)}
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-semibold"
              >
                <option value="A">Shift A (06:00 - 14:00)</option>
                <option value="B">Shift B (14:00 - 22:00)</option>
                <option value="C">Shift C (22:00 - 06:00)</option>
              </select>
            </div>

            <div>
              <label className="block text-slate-600 mb-1">Supervisor Name *</label>
              <input
                type="text"
                value={supervisorName}
                onChange={(e) => setSupervisorName(e.target.value)}
                required
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2"
              />
            </div>
          </div>

          {/* Product Selection */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-slate-600 mb-1">Output Product *</label>
              <select
                value={selectedProductId}
                onChange={(e) => setSelectedProductId(e.target.value)}
                required
                className="w-full bg-white border border-slate-300 rounded-lg p-2 font-medium"
              >
                {products.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.code}) — {p.standard_abv_pct}% ABV
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-slate-600 mb-1">Downtime (Hours)</label>
              <input
                type="number"
                step="0.1"
                value={downtimeHours}
                onChange={(e) => setDowntimeHours(e.target.value)}
                className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
              />
            </div>
          </div>

          {/* Feedstock & Direct Consumables */}
          <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-3">
            <div className="flex items-center gap-2 font-semibold text-slate-800">
              <Wheat className="w-4 h-4 text-emerald-600" />
              <span>Direct Material Feedstock Consumption</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-slate-600 mb-1">Grain Feedstock *</label>
                <select
                  value={selectedGrainTypeId}
                  onChange={(e) => setSelectedGrainTypeId(e.target.value)}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2"
                >
                  {grainTypes.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.name} ({g.code})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Grain Lot Source</label>
                <select
                  value={selectedLotId}
                  onChange={(e) => setSelectedLotId(e.target.value)}
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono text-[11px]"
                >
                  <option value="">Unallocated (Auto-Derive MWA Cost)</option>
                  {availableLots.map((lot) => (
                    <option key={lot.id} value={lot.id}>
                      {lot.lot_code} (Avail: {num(lot.available_quantity_kg).toFixed(0)} kg @ ₹{num(lot.unit_cost_per_kg).toFixed(2)})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Grain Consumption (kg) *</label>
                <input
                  type="number"
                  value={grainQuantity}
                  onChange={(e) => setGrainQuantity(e.target.value)}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
              <div>
                <label className="block text-slate-600 mb-1">Enzymes & Chemicals (kg)</label>
                <input
                  type="number"
                  value={enzymeQuantity}
                  onChange={(e) => setEnzymeQuantity(e.target.value)}
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>
              <div>
                <label className="block text-slate-600 mb-1">DDGS Output (kg)</label>
                <input
                  type="number"
                  value={ddgsQuantity}
                  onChange={(e) => setDdgsQuantity(e.target.value)}
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>
            </div>
          </div>

          {/* Outputs */}
          <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-3">
            <div className="flex items-center gap-2 font-semibold text-slate-800">
              <Droplets className="w-4 h-4 text-emerald-600" />
              <span>Distillation Output (Standard Volume at 20°C)</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
              <div>
                <label className="block text-slate-600 mb-1">Standard Volume (L) *</label>
                <input
                  type="number"
                  value={standardVolume}
                  onChange={(e) => {
                    const std = e.target.value;
                    setStandardVolume(std);
                    const val = Number(std);
                    if (val > 100) {
                      setSaleableVolume(String(val - Number(rejectedVolume || 100)));
                    }
                  }}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Saleable Volume (L) *</label>
                <input
                  type="number"
                  value={saleableVolume}
                  onChange={(e) => setSaleableVolume(e.target.value)}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Rejected Volume (L)</label>
                <input
                  type="number"
                  value={rejectedVolume}
                  onChange={(e) => {
                    const rej = e.target.value;
                    setRejectedVolume(rej);
                    const std = Number(standardVolume);
                    if (std > 0) setSaleableVolume(String(Math.max(0, std - Number(rej))));
                  }}
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Alcohol by Volume (ABV %)*</label>
                <input
                  type="number"
                  step="0.01"
                  value={abvPercent}
                  onChange={(e) => setAbvPercent(e.target.value)}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>
            </div>
          </div>

          {/* Live Operational Yield Telemetry */}
          {num(standardVolume) > 0 && num(grainQuantity) > 0 && (
            <div className="p-3.5 bg-emerald-50/70 border border-emerald-200 rounded-xl">
              <span className="text-[10px] font-bold text-emerald-800 uppercase tracking-wider block mb-2">
                Live Shift Conversion Telemetry
              </span>
              <div className="grid grid-cols-3 gap-2 text-center">
                <div className="bg-white p-2 rounded-lg border border-emerald-100 shadow-xs">
                  <span className="text-[10px] text-slate-400 block font-semibold">Standard Output</span>
                  <span className="text-xs font-mono font-bold text-slate-800">
                    {(num(standardVolume) / 1000).toFixed(2)} KL
                  </span>
                </div>
                <div className="bg-white p-2 rounded-lg border border-emerald-100 shadow-xs">
                  <span className="text-[10px] text-slate-400 block font-semibold">Pure Alcohol Basis</span>
                  <span className="text-xs font-mono font-bold text-emerald-700">
                    {(((num(standardVolume) / 1000) * num(abvPercent)) / 100).toFixed(2)} KLAA
                  </span>
                </div>
                <div className="bg-white p-2 rounded-lg border border-emerald-100 shadow-xs">
                  <span className="text-[10px] text-slate-400 block font-semibold">Process Yield</span>
                  <span className="text-xs font-mono font-bold text-emerald-700">
                    {(num(standardVolume) / (num(grainQuantity) / 1000)).toFixed(1)} L / MT
                  </span>
                </div>
              </div>
            </div>
          )}

          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsCreateOpen(false)}
              className="px-4 py-2 border border-slate-300 rounded-lg text-slate-600"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold rounded-lg shadow-xs"
            >
              {submitting ? 'Recording Run...' : 'Save Draft Run'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

