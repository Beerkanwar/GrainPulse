import React, { useEffect, useState } from 'react';
import { apiRequest } from '@/api/client';
import { StatusBadge } from '@/components/common/StatusBadge';
import { Modal } from '@/components/common/Modal';
import { useAuth } from '@/context/AuthContext';
import {
  Plus,
  Search,
  Filter,
  Truck,
  ArrowRight,
  CheckCircle2,
  AlertCircle,
  FileText,
  DollarSign,
  Scale,
} from 'lucide-react';

interface GoodsReceipt {
  id: string;
  grn_number: string;
  plant_code: string;
  supplier_id: string;
  supplier_name: string;
  grain_type_id: string;
  grain_type_name: string;
  vehicle_number: string;
  weighbridge_ticket: string;
  gross_weight_kg: number;
  tare_weight_kg: number;
  net_weight_kg: number;
  accepted_weight_kg: number;
  receipt_date: string;
  status: string;
  invoice_number: string;
  invoice_base_amount: number;
  freight_amount: number;
  unloading_amount: number;
  recoverable_gst_amount: number;
  eligible_landed_amount: number;
  landed_cost_per_kg: number;
  posted_at?: string;
  sample_id?: string;
  sample_status?: string;
}

interface SupplierOption {
  id: string;
  code: string;
  name: string;
}

interface GrainTypeOption {
  id: string;
  code: string;
  name: string;
}

export const ReceiptsPage: React.FC = () => {
  const [receipts, setReceipts] = useState<GoodsReceipt[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierOption[]>([]);
  const [grainTypes, setGrainTypes] = useState<GrainTypeOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [selectedReceipt, setSelectedReceipt] = useState<GoodsReceipt | null>(null);

  // Form state
  const [supplierId, setSupplierId] = useState('');
  const [grainTypeId, setGrainTypeId] = useState('');
  const [vehicleNumber, setVehicleNumber] = useState('');
  const [weighbridgeTicket, setWeighbridgeTicket] = useState('');
  const [grossWeight, setGrossWeight] = useState('');
  const [tareWeight, setTareWeight] = useState('');
  const [invoiceNumber, setInvoiceNumber] = useState('');
  const [invoiceBaseAmount, setInvoiceBaseAmount] = useState('');
  const [freightAmount, setFreightAmount] = useState('0');
  const [unloadingAmount, setUnloadingAmount] = useState('0');
  const [recoverableGst, setRecoverableGst] = useState('0');
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const { hasAnyRole } = useAuth();
  const canCreate = hasAnyRole(['Administrator', 'Stores Manager', 'Procurement Manager']);
  const canPost = hasAnyRole(['Administrator', 'Stores Manager']);

  const loadData = async () => {
    try {
      setLoading(true);
      const [rcpts, sups, grains] = await Promise.all([
        apiRequest<GoodsReceipt[]>('/receipts'),
        apiRequest<SupplierOption[]>('/masters/suppliers?active_only=true'),
        apiRequest<GrainTypeOption[]>('/masters/grain-types?active_only=true'),
      ]);
      setReceipts(rcpts);
      setSuppliers(sups);
      setGrainTypes(grains);
      if (sups.length > 0) setSupplierId(sups[0].id);
      if (grains.length > 0) setGrainTypeId(grains[0].id);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const netPreview =
    Number(grossWeight || 0) > Number(tareWeight || 0)
      ? Number(grossWeight) - Number(tareWeight)
      : 0;

  const handleCreateReceipt = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    if (Number(grossWeight) <= Number(tareWeight)) {
      setFormError('Gross weight must be strictly greater than tare weight.');
      return;
    }

    try {
      setSubmitting(true);
      await apiRequest('/receipts', {
        method: 'POST',
        body: JSON.stringify({
          supplier_id: supplierId,
          grain_type_id: grainTypeId,
          vehicle_number: vehicleNumber,
          weighbridge_ticket: weighbridgeTicket,
          gross_weight_kg: Number(grossWeight),
          tare_weight_kg: Number(tareWeight),
          invoice_number: invoiceNumber,
          invoice_base_amount: Number(invoiceBaseAmount || 0),
          freight_amount: Number(freightAmount || 0),
          unloading_amount: Number(unloadingAmount || 0),
          recoverable_gst_amount: Number(recoverableGst || 0),
        }),
      });
      setIsCreateOpen(false);
      resetForm();
      loadData();
    } catch (err: any) {
      setFormError(err.message || 'Failed to create goods receipt');
    } finally {
      setSubmitting(false);
    }
  };

  const resetForm = () => {
    setVehicleNumber('');
    setWeighbridgeTicket('');
    setGrossWeight('');
    setTareWeight('');
    setInvoiceNumber('');
    setInvoiceBaseAmount('');
    setFreightAmount('0');
    setUnloadingAmount('0');
    setRecoverableGst('0');
  };

  const handleSubmitForQc = async (id: string) => {
    try {
      await apiRequest(`/receipts/${id}/submit`, { method: 'POST' });
      loadData();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handlePostReceipt = async (id: string) => {
    try {
      await apiRequest(`/inventory/post-receipt/${id}`, {
        method: 'POST',
        body: JSON.stringify({}),
      });
      loadData();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const filteredReceipts = receipts.filter((r) => {
    const matchesSearch =
      r.grn_number.toLowerCase().includes(search.toLowerCase()) ||
      r.vehicle_number.toLowerCase().includes(search.toLowerCase()) ||
      r.weighbridge_ticket.toLowerCase().includes(search.toLowerCase()) ||
      (r.supplier_name && r.supplier_name.toLowerCase().includes(search.toLowerCase()));
    const matchesStatus = statusFilter ? r.status === statusFilter : true;
    return matchesSearch && matchesStatus;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">Grain Goods Receipts & Weighbridge</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Weighbridge gross/tare recording, landed cost calculation, and stock posting
          </p>
        </div>

        {canCreate && (
          <button
            onClick={() => setIsCreateOpen(true)}
            className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-xs font-semibold shadow-xs transition-colors"
          >
            <Plus className="w-4 h-4" />
            <span>Record Goods Receipt (GRN)</span>
          </button>
        )}
      </div>

      {/* Filters Bar */}
      <div className="flex flex-col sm:flex-row items-center gap-3 bg-white p-4 rounded-xl border border-slate-200">
        <div className="relative flex-1 w-full">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by GRN, vehicle, weighbridge ticket, supplier..."
            className="w-full bg-slate-50 border border-slate-200 rounded-lg pl-9 pr-4 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-emerald-500 w-full sm:w-auto"
        >
          <option value="">All Statuses</option>
          <option value="DRAFT">Draft</option>
          <option value="QC_PENDING">QC Pending</option>
          <option value="ACCEPTED">Accepted</option>
          <option value="POSTED">Posted to Stock</option>
          <option value="REJECTED">Rejected</option>
        </select>
      </div>

      {/* Receipts Data Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">GRN #</th>
                <th className="py-3 px-4">Date</th>
                <th className="py-3 px-4">Supplier</th>
                <th className="py-3 px-4">Vehicle / WB</th>
                <th className="py-3 px-4 text-right">Net Weight</th>
                <th className="py-3 px-4 text-right">Landed ₹/kg</th>
                <th className="py-3 px-4 text-center">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredReceipts.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-8 text-center text-slate-400">
                    No goods receipts found matching your filters.
                  </td>
                </tr>
              ) : (
                filteredReceipts.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 px-4 font-mono font-medium text-slate-900">{r.grn_number}</td>
                    <td className="py-3 px-4 text-slate-500">{new Date(r.receipt_date).toLocaleDateString('en-IN')}</td>
                    <td className="py-3 px-4 font-medium text-slate-800">{r.supplier_name}</td>
                    <td className="py-3 px-4 font-mono text-slate-600">
                      <div>{r.vehicle_number}</div>
                      <div className="text-[10px] text-slate-400">Ticket: {r.weighbridge_ticket}</div>
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-semibold text-slate-900">
                      {(r.net_weight_kg / 1000).toFixed(3)} MT
                      <div className="text-[10px] text-slate-400 font-normal">
                        {r.net_weight_kg.toLocaleString()} kg
                      </div>
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-semibold text-emerald-700">
                      {r.landed_cost_per_kg > 0 ? `₹${r.landed_cost_per_kg.toFixed(4)}` : '—'}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <StatusBadge status={r.status} size="sm" />
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        {r.status === 'DRAFT' && (
                          <button
                            onClick={() => handleSubmitForQc(r.id)}
                            className="px-2.5 py-1 bg-amber-50 hover:bg-amber-100 text-amber-700 border border-amber-200 rounded text-[11px] font-medium transition-colors"
                          >
                            Submit QC
                          </button>
                        )}
                        {(r.status === 'ACCEPTED' || r.status === 'ACCEPTED_WITH_DEVIATION') && canPost && (
                          <button
                            onClick={() => handlePostReceipt(r.id)}
                            className="px-2.5 py-1 bg-emerald-600 hover:bg-emerald-500 text-white rounded text-[11px] font-semibold transition-colors flex items-center gap-1"
                          >
                            <CheckCircle2 className="w-3 h-3" />
                            <span>Post Stock</span>
                          </button>
                        )}
                        <button
                          onClick={() => setSelectedReceipt(r)}
                          className="px-2 py-1 text-slate-600 hover:bg-slate-100 rounded text-[11px]"
                        >
                          Details
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create Goods Receipt Modal */}
      <Modal
        isOpen={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
        title="Record Goods Receipt & Weighbridge Details"
        maxWidth="3xl"
      >
        <form onSubmit={handleCreateReceipt} className="space-y-4 text-xs">
          {formError && (
            <div className="p-3 bg-rose-50 border border-rose-200 rounded-lg text-rose-700 text-xs">
              {formError}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Supplier *</label>
              <select
                value={supplierId}
                onChange={(e) => setSupplierId(e.target.value)}
                required
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 text-slate-800"
              >
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block font-medium text-slate-700 mb-1">Grain Type *</label>
              <select
                value={grainTypeId}
                onChange={(e) => setGrainTypeId(e.target.value)}
                required
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 text-slate-800"
              >
                {grainTypes.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name} ({g.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block font-medium text-slate-700 mb-1">Vehicle Truck Number *</label>
              <input
                type="text"
                placeholder="e.g. JH09AB1234"
                value={vehicleNumber}
                onChange={(e) => setVehicleNumber(e.target.value.toUpperCase())}
                required
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-mono uppercase"
              />
            </div>

            <div>
              <label className="block font-medium text-slate-700 mb-1">Weighbridge Ticket ID *</label>
              <input
                type="text"
                placeholder="e.g. WB-2026-0042"
                value={weighbridgeTicket}
                onChange={(e) => setWeighbridgeTicket(e.target.value.toUpperCase())}
                required
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-mono"
              />
            </div>
          </div>

          {/* Weighbridge Section */}
          <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-3">
            <div className="flex items-center gap-2 font-semibold text-slate-800">
              <Scale className="w-4 h-4 text-emerald-600" />
              <span>Weighbridge Measurement (kg)</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div>
                <label className="block text-slate-600 mb-1">Gross Weight (kg) *</label>
                <input
                  type="number"
                  step="0.001"
                  placeholder="e.g. 42180"
                  value={grossWeight}
                  onChange={(e) => setGrossWeight(e.target.value)}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Tare Weight (kg) *</label>
                <input
                  type="number"
                  step="0.001"
                  placeholder="e.g. 15120"
                  value={tareWeight}
                  onChange={(e) => setTareWeight(e.target.value)}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Net Weight (Backend Calculated)</label>
                <div className="w-full bg-slate-100 border border-slate-300 rounded-lg p-2 font-mono font-bold text-emerald-700">
                  {netPreview > 0 ? `${netPreview.toLocaleString()} kg (${(netPreview / 1000).toFixed(3)} MT)` : '—'}
                </div>
              </div>
            </div>
          </div>

          {/* Commercial Charges Section */}
          <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl space-y-3">
            <div className="flex items-center gap-2 font-semibold text-slate-800">
              <DollarSign className="w-4 h-4 text-emerald-600" />
              <span>Commercial & Landed Cost Elements (INR)</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div>
                <label className="block text-slate-600 mb-1">Invoice Number</label>
                <input
                  type="text"
                  placeholder="e.g. INV-2026-901"
                  value={invoiceNumber}
                  onChange={(e) => setInvoiceNumber(e.target.value)}
                  className="w-full bg-white border border-slate-300 rounded-lg p-2"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Invoice Base Amount (₹) *</label>
                <input
                  type="number"
                  step="0.01"
                  placeholder="e.g. 756000.00"
                  value={invoiceBaseAmount}
                  onChange={(e) => setInvoiceBaseAmount(e.target.value)}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Freight (₹)</label>
                <input
                  type="number"
                  step="0.01"
                  value={freightAmount}
                  onChange={(e) => setFreightAmount(e.target.value)}
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Unloading Charges (₹)</label>
                <input
                  type="number"
                  step="0.01"
                  value={unloadingAmount}
                  onChange={(e) => setUnloadingAmount(e.target.value)}
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Recoverable Input GST (₹)</label>
                <input
                  type="number"
                  step="0.01"
                  value={recoverableGst}
                  onChange={(e) => setRecoverableGst(e.target.value)}
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
                <span className="text-[10px] text-slate-400 mt-0.5 block">
                  Excluded from landed cost per company accounting policy
                </span>
              </div>
            </div>
          </div>

          <div className="flex justify-end gap-3 pt-3 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsCreateOpen(false)}
              className="px-4 py-2 border border-slate-300 rounded-lg text-slate-600 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold rounded-lg shadow-xs"
            >
              {submitting ? 'Creating GRN...' : 'Save Draft GRN'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Details View Modal */}
      {selectedReceipt && (
        <Modal
          isOpen={!!selectedReceipt}
          onClose={() => setSelectedReceipt(null)}
          title={`Goods Receipt: ${selectedReceipt.grn_number}`}
        >
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 bg-slate-50 p-4 rounded-xl border border-slate-200">
              <div>
                <span className="text-slate-400 block">Supplier</span>
                <span className="font-semibold text-slate-900">{selectedReceipt.supplier_name}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Vehicle & Weighbridge Ticket</span>
                <span className="font-mono text-slate-900">{selectedReceipt.vehicle_number} | {selectedReceipt.weighbridge_ticket}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Gross / Tare / Net Weight</span>
                <span className="font-mono text-slate-900">
                  {selectedReceipt.gross_weight_kg.toLocaleString()} - {selectedReceipt.tare_weight_kg.toLocaleString()} = {selectedReceipt.net_weight_kg.toLocaleString()} kg
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Eligible Landed Cost Amount</span>
                <span className="font-mono font-bold text-emerald-700">₹{selectedReceipt.eligible_landed_amount.toLocaleString()}</span>
              </div>
              <div>
                <span className="text-slate-400 block">Landed Cost / kg</span>
                <span className="font-mono font-bold text-emerald-700">₹{selectedReceipt.landed_cost_per_kg.toFixed(4)} / kg</span>
              </div>
              <div>
                <span className="text-slate-400 block">Status</span>
                <StatusBadge status={selectedReceipt.status} />
              </div>
            </div>

            <div className="flex justify-end pt-3">
              <button
                onClick={() => setSelectedReceipt(null)}
                className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg"
              >
                Close
              </button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
};
