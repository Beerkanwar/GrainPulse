import React, { useEffect, useState } from 'react';
import { apiRequest } from '@/api/client';
import { StatusBadge } from '@/components/common/StatusBadge';
import { Modal } from '@/components/common/Modal';
import { useAuth } from '@/context/AuthContext';
import { num, formatNumber, formatDate } from '@/utils/formatters';
import {
  FlaskConical,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  FileText,
  Search,
  Filter,
} from 'lucide-react';

interface TestResult {
  id: string;
  parameter_code: string;
  parameter_name: string;
  numeric_value: number | null;
  uom: string;
  method?: string;
  is_passed: boolean;
  notes?: string;
}

interface QualitySample {
  id: string;
  sample_number: string;
  sample_type: string;
  receipt_id?: string;
  production_run_id?: string;
  sample_date: string;
  sampler_name?: string;
  lab_name?: string;
  status: string;
  decision_by?: string;
  decision_at?: string;
  deviation_reason?: string;
  remarks?: string;
  results: TestResult[];
}

export const QualityPage: React.FC = () => {
  const [samples, setSamples] = useState<QualitySample[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');

  const [selectedSample, setSelectedSample] = useState<QualitySample | null>(null);
  const [isTestModalOpen, setIsTestModalOpen] = useState(false);
  const [isDecisionModalOpen, setIsDecisionModalOpen] = useState(false);

  // Test results state
  const [moisture, setMoisture] = useState('13.2');
  const [foreignMatter, setForeignMatter] = useState('0.8');
  const [brokenGrains, setBrokenGrains] = useState('85.0');
  const [starchContent, setStarchContent] = useState('68.0');

  // Decision state
  const [decision, setDecision] = useState<'ACCEPTED' | 'ACCEPTED_WITH_DEVIATION' | 'REJECTED'>('ACCEPTED');
  const [deviationReason, setDeviationReason] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const { hasAnyRole } = useAuth();
  const canApprove = hasAnyRole(['Administrator', 'QC Manager']);

  const loadSamples = async () => {
    try {
      setLoading(true);
      const data = await apiRequest<QualitySample[]>('/quality/samples');
      setSamples(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSamples();
  }, []);

  const openTestEntry = (s: QualitySample) => {
    setSelectedSample(s);
    // Populate existing values if any
    const m = s.results.find((r) => r.parameter_code === 'MOISTURE')?.numeric_value;
    const fm = s.results.find((r) => r.parameter_code === 'FOREIGN_MATTER')?.numeric_value;
    const bg = s.results.find((r) => r.parameter_code === 'BROKEN_GRAINS')?.numeric_value;
    const st = s.results.find((r) => r.parameter_code === 'STARCH_CONTENT')?.numeric_value;

    if (m !== undefined) setMoisture(String(m));
    if (fm !== undefined) setForeignMatter(String(fm));
    if (bg !== undefined) setBrokenGrains(String(bg));
    if (st !== undefined) setStarchContent(String(st));

    setIsTestModalOpen(true);
  };

  const handleSaveResults = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedSample) return;

    try {
      setSubmitting(true);
      await apiRequest(`/quality/samples/${selectedSample.id}/results`, {
        method: 'POST',
        body: JSON.stringify([
          { parameter_code: 'MOISTURE', parameter_name: 'Moisture Content', numeric_value: Number(moisture), uom: '%' },
          { parameter_code: 'FOREIGN_MATTER', parameter_name: 'Foreign Matter', numeric_value: Number(foreignMatter), uom: '%' },
          { parameter_code: 'BROKEN_GRAINS', parameter_name: 'Broken Grains', numeric_value: Number(brokenGrains), uom: '%' },
          { parameter_code: 'STARCH_CONTENT', parameter_name: 'Starch Content', numeric_value: Number(starchContent), uom: '%' },
        ]),
      });
      setIsTestModalOpen(false);
      loadSamples();
    } catch (err: any) {
      alert(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const openDecisionModal = (s: QualitySample) => {
    setSelectedSample(s);
    setDecision('ACCEPTED');
    setDeviationReason('');
    setIsDecisionModalOpen(true);
  };

  const handleSaveDecision = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedSample) return;

    if (decision === 'ACCEPTED_WITH_DEVIATION' && !deviationReason.trim()) {
      alert('Deviation reason is mandatory for ACCEPTED_WITH_DEVIATION.');
      return;
    }

    try {
      setSubmitting(true);
      await apiRequest(`/quality/samples/${selectedSample.id}/decision`, {
        method: 'POST',
        body: JSON.stringify({
          decision,
          deviation_reason: decision === 'ACCEPTED_WITH_DEVIATION' ? deviationReason : undefined,
        }),
      });
      setIsDecisionModalOpen(false);
      loadSamples();
    } catch (err: any) {
      alert(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const filteredSamples = samples.filter((s) => {
    const matchesSearch = s.sample_number.toLowerCase().includes(search.toLowerCase());
    const matchesStatus = statusFilter ? s.status === statusFilter : true;
    return matchesSearch && matchesStatus;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">Quality Control & Laboratory Register</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Test parameters verification, NIR spectrometry results, and release/rejection decisions
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs font-mono text-emerald-700 bg-emerald-50 px-3 py-1.5 rounded-lg border border-emerald-200">
          <FlaskConical className="w-4 h-4 text-emerald-600" />
          <span>Rice Spec v1.0 (Moisture ≤ 14%, Starch ≥ 60%)</span>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-col sm:flex-row items-center gap-3 bg-white p-4 rounded-xl border border-slate-200">
        <div className="relative flex-1 w-full">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by sample number..."
            className="w-full bg-slate-50 border border-slate-200 rounded-lg pl-9 pr-4 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-500"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-emerald-500 w-full sm:w-auto"
        >
          <option value="">All Statuses</option>
          <option value="PENDING">Pending Decision</option>
          <option value="ACCEPTED">Accepted</option>
          <option value="ACCEPTED_WITH_DEVIATION">Accepted with Deviation</option>
          <option value="REJECTED">Rejected</option>
        </select>
      </div>

      {/* Samples Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Sample #</th>
                <th className="py-3 px-4">Date</th>
                <th className="py-3 px-4">Type</th>
                <th className="py-3 px-4">Tested Parameters</th>
                <th className="py-3 px-4 text-center">Status</th>
                <th className="py-3 px-4">Decision By</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredSamples.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-400">
                    No quality samples found matching filters.
                  </td>
                </tr>
              ) : (
                filteredSamples.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 px-4 font-mono font-medium text-slate-900">{s.sample_number}</td>
                    <td className="py-3 px-4 text-slate-500 font-medium">{formatDate(s.sample_date)}</td>
                    <td className="py-3 px-4">
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 text-slate-700">
                        {s.sample_type}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      {s.results.length === 0 ? (
                        <span className="text-slate-400 italic">No test results recorded</span>
                      ) : (
                        <div className="flex flex-wrap gap-1.5">
                          {s.results.map((r) => {
                            const formattedVal = r.numeric_value !== null ? formatNumber(r.numeric_value, 2) : '—';
                            const paramLabel = r.parameter_code.replace(/_/g, ' ');
                            return (
                              <span
                                key={r.id}
                                className={`px-2 py-0.5 rounded-md text-[10px] font-mono font-medium border ${
                                  r.is_passed
                                    ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                                    : 'bg-rose-50 text-rose-800 border-rose-200'
                                }`}
                              >
                                <span className="font-sans font-semibold capitalize text-slate-600 mr-1">{paramLabel}:</span>
                                <span>{formattedVal}{r.uom}</span>
                              </span>
                            );
                          })}
                        </div>
                      )}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <StatusBadge status={s.status} size="sm" />
                    </td>
                    <td className="py-3 px-4 text-slate-600 font-medium">
                      {s.decision_by || '—'}
                      {s.deviation_reason && (
                        <div className="text-[10px] text-amber-600 truncate max-w-xs">
                          Dev: {s.deviation_reason}
                        </div>
                      )}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() => openTestEntry(s)}
                          className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded text-[11px] font-medium"
                        >
                          Record Tests
                        </button>
                        {canApprove && (
                          <button
                            onClick={() => openDecisionModal(s)}
                            className="px-2.5 py-1 bg-emerald-600 hover:bg-emerald-500 text-white rounded text-[11px] font-semibold"
                          >
                            Decision
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Record Tests Modal */}
      {selectedSample && (
        <Modal
          isOpen={isTestModalOpen}
          onClose={() => setIsTestModalOpen(false)}
          title={`Record Laboratory Test Results: ${selectedSample.sample_number}`}
        >
          <form onSubmit={handleSaveResults} className="space-y-4 text-xs">
            <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl space-y-1">
              <span className="font-semibold text-slate-800">Broken Rice Specification (v1.0 Standard)</span>
              <p className="text-slate-500 text-[11px]">
                Moisture: Max 14.0% &bull; Foreign Matter: Max 2.0% &bull; Broken: Min 70.0% &bull; Starch: Min 60.0%
              </p>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-slate-600 mb-1">Moisture Content (%) *</label>
                <input
                  type="number"
                  step="0.01"
                  value={moisture}
                  onChange={(e) => setMoisture(e.target.value)}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Foreign Matter (%) *</label>
                <input
                  type="number"
                  step="0.01"
                  value={foreignMatter}
                  onChange={(e) => setForeignMatter(e.target.value)}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Broken Grains (%) *</label>
                <input
                  type="number"
                  step="0.01"
                  value={brokenGrains}
                  onChange={(e) => setBrokenGrains(e.target.value)}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>

              <div>
                <label className="block text-slate-600 mb-1">Total Starch Content (%) *</label>
                <input
                  type="number"
                  step="0.01"
                  value={starchContent}
                  onChange={(e) => setStarchContent(e.target.value)}
                  required
                  className="w-full bg-white border border-slate-300 rounded-lg p-2 font-mono"
                />
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setIsTestModalOpen(false)}
                className="px-3 py-1.5 border border-slate-300 rounded-lg text-slate-600"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold rounded-lg"
              >
                {submitting ? 'Saving...' : 'Save Test Results'}
              </button>
            </div>
          </form>
        </Modal>
      )}

      {/* Decision Modal */}
      {selectedSample && (
        <Modal
          isOpen={isDecisionModalOpen}
          onClose={() => setIsDecisionModalOpen(false)}
          title={`Submit Quality Decision: ${selectedSample.sample_number}`}
        >
          <form onSubmit={handleSaveDecision} className="space-y-4 text-xs">
            <div>
              <label className="block text-slate-700 font-semibold mb-2">Decision *</label>
              <div className="grid grid-cols-3 gap-2">
                <button
                  type="button"
                  onClick={() => setDecision('ACCEPTED')}
                  className={`p-3 rounded-xl border text-center transition-all ${
                    decision === 'ACCEPTED'
                      ? 'bg-emerald-50 border-emerald-500 text-emerald-800 font-semibold'
                      : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  <CheckCircle2 className="w-5 h-5 mx-auto mb-1 text-emerald-600" />
                  <span>Accept Lot</span>
                </button>

                <button
                  type="button"
                  onClick={() => setDecision('ACCEPTED_WITH_DEVIATION')}
                  className={`p-3 rounded-xl border text-center transition-all ${
                    decision === 'ACCEPTED_WITH_DEVIATION'
                      ? 'bg-amber-50 border-amber-500 text-amber-800 font-semibold'
                      : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  <AlertTriangle className="w-5 h-5 mx-auto mb-1 text-amber-600" />
                  <span>Deviation Accept</span>
                </button>

                <button
                  type="button"
                  onClick={() => setDecision('REJECTED')}
                  className={`p-3 rounded-xl border text-center transition-all ${
                    decision === 'REJECTED'
                      ? 'bg-rose-50 border-rose-500 text-rose-800 font-semibold'
                      : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  <XCircle className="w-5 h-5 mx-auto mb-1 text-rose-600" />
                  <span>Reject Lot</span>
                </button>
              </div>
            </div>

            {decision === 'ACCEPTED_WITH_DEVIATION' && (
              <div>
                <label className="block font-semibold text-amber-900 mb-1">
                  Deviation Justification Reason * (Mandatory)
                </label>
                <textarea
                  value={deviationReason}
                  onChange={(e) => setDeviationReason(e.target.value)}
                  required
                  rows={3}
                  placeholder="Explain why this batch is accepted despite exceeding specification thresholds..."
                  className="w-full bg-white border border-amber-300 rounded-lg p-2.5 text-slate-800 focus:outline-none focus:ring-2 focus:ring-amber-500"
                ></textarea>
              </div>
            )}

            {decision === 'REJECTED' && (
              <div className="p-3 bg-rose-50 border border-rose-200 rounded-lg text-rose-700 text-xs">
                <strong>Important Guardrail:</strong> Rejecting this sample will mark the receipt note as REJECTED. Material will be blocked from ever entering available inventory or being issued for production.
              </div>
            )}

            <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setIsDecisionModalOpen(false)}
                className="px-3 py-1.5 border border-slate-300 rounded-lg text-slate-600"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-4 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold rounded-lg shadow-xs"
              >
                {submitting ? 'Recording...' : 'Commit QC Decision'}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};

