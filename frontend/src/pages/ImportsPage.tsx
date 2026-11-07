import React, { useEffect, useState, useRef } from 'react';
import { apiRequest } from '@/api/client';
import { StatusBadge } from '@/components/common/StatusBadge';
import { Modal } from '@/components/common/Modal';
import { useAuth } from '@/context/AuthContext';
import {
  UploadCloud,
  FileCheck,
  AlertTriangle,
  Download,
  CheckCircle2,
  FileText,
  FileSpreadsheet,
} from 'lucide-react';

interface ImportBatch {
  id: string;
  import_type: string;
  filename: string;
  idempotency_key: string;
  total_rows: number;
  valid_rows: number;
  error_rows: number;
  status: string;
  committed_by?: string;
  rows?: any[];
}

const IMPORT_TYPES = [
  { type: 'grain_receipts', label: 'Grain Goods Receipts', desc: 'Weighbridge gross/tare and supplier details' },
  { type: 'quality_results', label: 'Quality Results', desc: 'Moisture, starch and physical test parameters' },
  { type: 'opening_inventory', label: 'Opening Inventory', desc: 'Lot-wise approved opening balances & MWA' },
  { type: 'grain_issues', label: 'Grain Issues', desc: 'Feedstock issues tied to production runs' },
  { type: 'production_runs', label: 'Production Runs', desc: 'Shift outputs, ABV and standard volume' },
  { type: 'production_inputs', label: 'Production Inputs', desc: 'Enzymes, chemicals and consumables' },
  { type: 'utility_readings', label: 'Utility Readings', desc: 'Steam, electricity, and water meter readings' },
  { type: 'rate_master', label: 'Rate Master', desc: 'Approved effective-dated variable item rates' },
];

export const ImportsPage: React.FC = () => {
  const [batches, setBatches] = useState<ImportBatch[]>([]);
  const [selectedType, setSelectedType] = useState('grain_receipts');
  const [currentBatch, setCurrentBatch] = useState<ImportBatch | null>(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [committing, setCommitting] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const { hasAnyRole } = useAuth();
  const canImport = hasAnyRole(['Administrator', 'Procurement Manager', 'Stores Manager']);

  const loadBatches = async () => {
    try {
      setLoading(true);
      const data = await apiRequest<ImportBatch[]>('/imports');
      setBatches(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBatches();
  }, []);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    try {
      setUploading(true);
      const batch = await apiRequest<ImportBatch>(`/imports/upload/${selectedType}`, {
        method: 'POST',
        body: formData,
      });
      setCurrentBatch(batch);
      loadBatches();
    } catch (err: any) {
      alert(err.message || 'Import failed');
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleCommit = async () => {
    if (!currentBatch) return;
    try {
      setCommitting(true);
      await apiRequest(`/imports/${currentBatch.id}/commit`, { method: 'POST' });
      setCurrentBatch(null);
      loadBatches();
      alert('Batch committed successfully! Valid rows have been posted to the database.');
    } catch (err: any) {
      alert(err.message);
    } finally {
      setCommitting(false);
    }
  };

  const handleDownloadErrors = (batchId: string) => {
    window.open(`/api/v1/imports/${batchId}/errors`, '_blank');
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">Controlled Data Import Engine</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Cryptographic SHA-256 deduplication, row-level validation, and idempotent batch commit
          </p>
        </div>
      </div>

      {/* Upload Zone */}
      <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
        <h2 className="text-sm font-bold text-slate-900">1. Select Import Template & Target Entity</h2>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          {IMPORT_TYPES.map((t) => (
            <button
              key={t.type}
              type="button"
              onClick={() => setSelectedType(t.type)}
              className={`text-left p-3 rounded-xl border transition-all text-xs ${
                selectedType === t.type
                  ? 'bg-emerald-50 border-emerald-500 text-emerald-900 font-semibold shadow-xs'
                  : 'bg-slate-50 border-slate-200 text-slate-600 hover:bg-slate-100'
              }`}
            >
              <div className="font-semibold text-xs truncate">{t.label}</div>
              <div className="text-[10px] text-slate-500 truncate mt-0.5">{t.desc}</div>
            </button>
          ))}
        </div>

        <div className="pt-3">
          <input
            type="file"
            accept=".csv"
            ref={fileInputRef}
            onChange={handleFileUpload}
            className="hidden"
            id="csvUploadInput"
          />

          <label
            htmlFor="csvUploadInput"
            className="border-2 border-dashed border-slate-300 hover:border-emerald-500 hover:bg-emerald-50/20 rounded-2xl p-8 flex flex-col items-center justify-center cursor-pointer transition-all text-center block"
          >
            <div className="w-12 h-12 rounded-full bg-slate-100 flex items-center justify-center text-slate-500 mb-3">
              <UploadCloud className="w-6 h-6 text-emerald-600" />
            </div>
            <span className="text-sm font-semibold text-slate-800 block">
              {uploading ? 'Validating CSV File...' : `Upload CSV for ${selectedType.replace('_', ' ').toUpperCase()}`}
            </span>
            <span className="text-xs text-slate-400 mt-1 block">
              Click to browse or drag and drop UTF-8 CSV with standard header row
            </span>
          </label>
        </div>
      </div>

      {/* Preview Section if batch uploaded */}
      {currentBatch && (
        <div className="bg-white p-6 rounded-xl border border-slate-200 shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-base font-bold text-slate-900">Validation Preview: {currentBatch.filename}</h2>
              <span className="text-xs text-slate-400 font-mono">Batch Key: {currentBatch.idempotency_key}</span>
            </div>

            <div className="flex items-center gap-2">
              {currentBatch.error_rows > 0 && (
                <button
                  onClick={() => handleDownloadErrors(currentBatch.id)}
                  className="px-3 py-1.5 bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 rounded-lg text-xs font-semibold flex items-center gap-1.5"
                >
                  <Download className="w-4 h-4" />
                  <span>Download Error Report ({currentBatch.error_rows})</span>
                </button>
              )}

              {currentBatch.valid_rows > 0 && (
                <button
                  onClick={handleCommit}
                  disabled={committing}
                  className="px-4 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 shadow-xs"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  <span>{committing ? 'Posting...' : `Commit ${currentBatch.valid_rows} Valid Rows`}</span>
                </button>
              )}
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4 text-center">
            <div className="p-4 bg-slate-50 border border-slate-200 rounded-xl">
              <span className="text-slate-400 text-xs block">Total Rows In File</span>
              <span className="text-xl font-bold font-mono text-slate-800">{currentBatch.total_rows}</span>
            </div>
            <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl">
              <span className="text-emerald-700 text-xs block">Valid Rows (Ready to Commit)</span>
              <span className="text-xl font-bold font-mono text-emerald-800">{currentBatch.valid_rows}</span>
            </div>
            <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl">
              <span className="text-rose-700 text-xs block">Rejected Error Rows</span>
              <span className="text-xl font-bold font-mono text-rose-800">{currentBatch.error_rows}</span>
            </div>
          </div>
        </div>
      )}

      {/* Import History */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900 tracking-tight">Import Batch Log</h2>
            <p className="text-xs text-slate-500">
              Audit trail of previous file uploads, checksum validation, and committed rows
            </p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Filename</th>
                <th className="py-3 px-4">Entity Type</th>
                <th className="py-3 px-4 font-mono">Idempotency Key</th>
                <th className="py-3 px-4 text-right">Total Rows</th>
                <th className="py-3 px-4 text-right">Valid Rows</th>
                <th className="py-3 px-4 text-right">Error Rows</th>
                <th className="py-3 px-4 text-center">Status</th>
                <th className="py-3 px-4">Committed By</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {batches.map((b) => (
                <tr key={b.id} className="hover:bg-slate-50/70 transition-colors">
                  <td className="py-3 px-4 font-medium text-slate-900">{b.filename}</td>
                  <td className="py-3 px-4 font-mono text-slate-600">{b.import_type}</td>
                  <td className="py-3 px-4 font-mono text-[11px] text-slate-400">{b.idempotency_key}</td>
                  <td className="py-3 px-4 text-right font-mono text-slate-800">{b.total_rows}</td>
                  <td className="py-3 px-4 text-right font-mono font-semibold text-emerald-700">{b.valid_rows}</td>
                  <td className="py-3 px-4 text-right font-mono font-semibold text-rose-700">{b.error_rows}</td>
                  <td className="py-3 px-4 text-center">
                    <StatusBadge status={b.status} size="sm" />
                  </td>
                  <td className="py-3 px-4 text-slate-600">{b.committed_by || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

