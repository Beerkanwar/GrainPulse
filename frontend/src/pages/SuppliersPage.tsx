import React, { useEffect, useState } from 'react';
import { apiRequest } from '@/api/client';
import { Modal } from '@/components/common/Modal';
import { useAuth } from '@/context/AuthContext';
import { Users, Plus, Search, Edit2, CheckCircle2, XCircle, TrendingUp, AlertTriangle } from 'lucide-react';
import { num, formatNumber, formatCurrency, formatPercentage } from '@/utils/formatters';

interface Supplier {
  id: string;
  code: string;
  name: string;
  category: string;
  gstin?: string;
  sap_vendor_code?: string;
  contact_person?: string;
  contact_phone?: string;
  address?: string;
  state?: string;
  active: boolean;
}

export const SuppliersPage: React.FC = () => {
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);

  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [category, setCategory] = useState('GRAIN_SUPPLIER');
  const [gstin, setGstin] = useState('');
  const [sapVendorCode, setSapVendorCode] = useState('');
  const [contactPerson, setContactPerson] = useState('');
  const [contactPhone, setContactPhone] = useState('');
  const [address, setAddress] = useState('');
  const [active, setActive] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const { hasAnyRole } = useAuth();
  const canEdit = hasAnyRole(['Administrator', 'Procurement Manager']);

  const [perfMap, setPerfMap] = useState<Record<string, any>>({});

  const loadSuppliers = async () => {
    try {
      setLoading(true);
      const [data, perfData] = await Promise.all([
        apiRequest<Supplier[]>('/masters/suppliers'),
        apiRequest<any[]>('/analytics/supplier-performance'),
      ]);
      setSuppliers(data);

      const pMap: Record<string, any> = {};
      perfData.forEach((p) => {
        pMap[p.supplier_code] = p;
      });
      setPerfMap(pMap);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSuppliers();
  }, []);

  const openCreateModal = () => {
    setEditingId(null);
    setCode('');
    setName('');
    setCategory('GRAIN_SUPPLIER');
    setGstin('');
    setSapVendorCode('');
    setContactPerson('');
    setContactPhone('');
    setAddress('');
    setActive(true);
    setIsModalOpen(true);
  };

  const openEditModal = (s: Supplier) => {
    setEditingId(s.id);
    setCode(s.code);
    setName(s.name);
    setCategory(s.category);
    setGstin(s.gstin || '');
    setSapVendorCode(s.sap_vendor_code || '');
    setContactPerson(s.contact_person || '');
    setContactPhone(s.contact_phone || '');
    setAddress(s.address || '');
    setActive(s.active);
    setIsModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setSubmitting(true);
      if (editingId) {
        await apiRequest(`/masters/suppliers/${editingId}`, {
          method: 'PUT',
          body: JSON.stringify({
            code,
            name,
            category,
            gstin,
            sap_vendor_code: sapVendorCode,
            contact_person: contactPerson,
            contact_phone: contactPhone,
            address,
            active,
          }),
        });
      } else {
        await apiRequest('/masters/suppliers', {
          method: 'POST',
          body: JSON.stringify({
            code,
            name,
            category,
            gstin,
            sap_vendor_code: sapVendorCode,
            contact_person: contactPerson,
            contact_phone: contactPhone,
            address,
            active,
          }),
        });
      }
      setIsModalOpen(false);
      loadSuppliers();
    } catch (err: any) {
      alert(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const filtered = suppliers.filter(
    (s) =>
      s.name.toLowerCase().includes(search.toLowerCase()) ||
      s.code.toLowerCase().includes(search.toLowerCase()) ||
      (s.gstin && s.gstin.toLowerCase().includes(search.toLowerCase())) ||
      (s.sap_vendor_code && s.sap_vendor_code.toLowerCase().includes(search.toLowerCase()))
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">Supplier Master Register</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Grain vendors, transporters, GSTIN registration, and SAP vendor code mappings
          </p>
        </div>

        {canEdit && (
          <button
            onClick={openCreateModal}
            className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-xs font-semibold shadow-xs transition-colors"
          >
            <Plus className="w-4 h-4" />
            <span>Add Supplier</span>
          </button>
        )}
      </div>

      <div className="bg-white p-4 rounded-xl border border-slate-200">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by supplier name, code, GSTIN, SAP code..."
            className="w-full bg-slate-50 border border-slate-200 rounded-lg pl-9 pr-4 py-1.5 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500"
          />
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Code</th>
                <th className="py-3 px-4">Supplier Name</th>
                <th className="py-3 px-4">Category</th>
                <th className="py-3 px-4 font-mono">SAP Code</th>
                <th className="py-3 px-4 text-right">Delivered (MT)</th>
                <th className="py-3 px-4 text-right">Avg Landed (₹/kg)</th>
                <th className="py-3 px-4 text-right">Rejection %</th>
                <th className="py-3 px-4 text-center">Status</th>
                {canEdit && <th className="py-3 px-4 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((s) => {
                const perf = perfMap[s.code];
                return (
                  <tr key={s.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 px-4 font-mono font-medium text-slate-900">{s.code}</td>
                    <td className="py-3 px-4">
                      <div className="font-medium text-slate-900">{s.name}</div>
                      <div className="text-[10px] text-slate-400 font-mono">GSTIN: {s.gstin || '—'}</div>
                    </td>
                    <td className="py-3 px-4">
                      <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-slate-100 text-slate-700">
                        {s.category.replace('_', ' ')}
                      </span>
                    </td>
                    <td className="py-3 px-4 font-mono text-emerald-700 font-semibold">{s.sap_vendor_code || '—'}</td>
                    <td className="py-3 px-4 text-right font-mono font-bold text-slate-900">
                      {perf ? `${formatNumber(perf.accepted_quantity_mt, 1)} MT` : '—'}
                      {perf && <span className="block text-[10px] text-slate-400 font-normal">{perf.receipts_count} receipts</span>}
                    </td>
                    <td className="py-3 px-4 text-right font-mono font-semibold text-emerald-700">
                      {perf ? formatCurrency(perf.weighted_landed_cost_per_kg, 4) : '—'}
                    </td>
                    <td className="py-3 px-4 text-right">
                      {perf ? (
                        <span
                          className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                            num(perf.rejection_rate_pct) === 0
                              ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                              : 'bg-amber-50 text-amber-700 border border-amber-200'
                          }`}
                        >
                          {formatPercentage(perf.rejection_rate_pct, 1)}
                        </span>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                          s.active ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-slate-100 text-slate-600'
                        }`}
                      >
                        {s.active ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                        <span>{s.active ? 'Active' : 'Inactive'}</span>
                      </span>
                    </td>
                    {canEdit && (
                      <td className="py-3 px-4 text-right">
                        <button
                          onClick={() => openEditModal(s)}
                          className="p-1.5 text-slate-400 hover:text-emerald-600 hover:bg-emerald-50 rounded-lg transition-colors"
                        >
                          <Edit2 className="w-4 h-4" />
                        </button>
                      </td>
                    )}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title={editingId ? 'Edit Supplier Master' : 'Add New Supplier Master'}
      >
        <form onSubmit={handleSave} className="space-y-4 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-slate-600 mb-1">Supplier Code *</label>
              <input
                type="text"
                value={code}
                onChange={(e) => setCode(e.target.value.toUpperCase())}
                required
                disabled={!!editingId}
                placeholder="e.g. SUP-006"
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-mono uppercase disabled:opacity-50"
              />
            </div>

            <div>
              <label className="block text-slate-600 mb-1">Category *</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-medium"
              >
                <option value="GRAIN_SUPPLIER">Grain Supplier</option>
                <option value="TRANSPORTER">Transporter</option>
                <option value="CHEMICAL_SUPPLIER">Chemicals / Enzymes Supplier</option>
                <option value="OTHER">Other Vendor</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-slate-600 mb-1">Supplier Name *</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              placeholder="e.g. Bokaro Agro Feeds Pvt Ltd"
              className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-medium"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-slate-600 mb-1">GSTIN Number</label>
              <input
                type="text"
                value={gstin}
                onChange={(e) => setGstin(e.target.value.toUpperCase())}
                placeholder="e.g. 20AAAB1234C1Z5"
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-mono uppercase"
              />
            </div>

            <div>
              <label className="block text-slate-600 mb-1">SAP Vendor Code</label>
              <input
                type="text"
                value={sapVendorCode}
                onChange={(e) => setSapVendorCode(e.target.value)}
                placeholder="e.g. SAP-V1006"
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2 font-mono"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-slate-600 mb-1">Contact Person</label>
              <input
                type="text"
                value={contactPerson}
                onChange={(e) => setContactPerson(e.target.value)}
                placeholder="e.g. Rajesh Agarwal"
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2"
              />
            </div>

            <div>
              <label className="block text-slate-600 mb-1">Phone Number</label>
              <input
                type="text"
                value={contactPhone}
                onChange={(e) => setContactPhone(e.target.value)}
                placeholder="+91 98765 43210"
                className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2"
              />
            </div>
          </div>

          <div>
            <label className="block text-slate-600 mb-1">Address & State</label>
            <input
              type="text"
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              placeholder="e.g. Ganj Road, Bokaro Steel City, Jharkhand"
              className="w-full bg-slate-50 border border-slate-300 rounded-lg p-2"
            />
          </div>

          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              id="activeCheckbox"
              checked={active}
              onChange={(e) => setActive(e.target.checked)}
              className="rounded text-emerald-600 focus:ring-emerald-500"
            />
            <label htmlFor="activeCheckbox" className="text-slate-700 font-medium">
              Supplier is Active (available for goods receipt recording)
            </label>
          </div>

          <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setIsModalOpen(false)}
              className="px-4 py-2 border border-slate-300 rounded-lg text-slate-600"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold rounded-lg shadow-xs"
            >
              {submitting ? 'Saving...' : 'Save Supplier'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};

