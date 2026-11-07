import React, { useEffect, useState } from 'react';
import { apiRequest } from '@/api/client';
import { Modal } from '@/components/common/Modal';
import { FileCheck2, Search, Filter, ShieldCheck, Eye, Download, ChevronLeft, ChevronRight, Calendar } from 'lucide-react';
import { formatDate } from '@/utils/formatters';

interface AuditEvent {
  id: string;
  actor_username: string;
  actor_role?: string;
  action: string;
  entity_type: string;
  entity_id?: string;
  before_state?: string;
  after_state?: string;
  reason?: string;
  ip_address?: string;
  timestamp: string;
}

export const AuditPage: React.FC = () => {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [actionFilter, setActionFilter] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize] = useState(50);
  const [totalCount, setTotalCount] = useState<number | null>(null);
  const [exporting, setExporting] = useState(false);
  const [selectedEvent, setSelectedEvent] = useState<AuditEvent | null>(null);

  const loadEvents = async () => {
    try {
      setLoading(true);
      const params = new URLSearchParams();
      params.append('limit', String(pageSize));
      params.append('offset', String((page - 1) * pageSize));
      if (actionFilter) params.append('action', actionFilter);
      if (startDate) params.append('start_date', new Date(startDate).toISOString());
      if (endDate) params.append('end_date', new Date(endDate + 'T23:59:59').toISOString());

      const token = localStorage.getItem('grainpulse_token');
      const response = await fetch(`/api/v1/audit-events?${params.toString()}`, {
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: 'application/json',
        },
      });

      if (!response.ok) {
        throw new Error(`Failed to load audit events (${response.status})`);
      }

      const totalHeader = response.headers.get('X-Total-Count');
      if (totalHeader) {
        setTotalCount(parseInt(totalHeader, 10));
      }

      const data = await response.json();
      setEvents(data);
    } catch (err) {
      console.error('Audit fetch error:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadEvents();
  }, [page, actionFilter, startDate, endDate]);

  const handleExport = async () => {
    try {
      setExporting(true);
      const params = new URLSearchParams();
      if (actionFilter) params.append('action', actionFilter);
      if (startDate) params.append('start_date', new Date(startDate).toISOString());
      if (endDate) params.append('end_date', new Date(endDate + 'T23:59:59').toISOString());

      const token = localStorage.getItem('grainpulse_token');
      const res = await fetch(`/api/v1/audit-events/export?${params.toString()}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (!res.ok) throw new Error('Export failed');
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `audit_trail_${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      console.error(err);
      alert('Failed to export audit trail');
    } finally {
      setExporting(false);
    }
  };

  const filtered = events.filter((e) => {
    if (!search) return true;
    const term = search.toLowerCase();
    return (
      e.actor_username.toLowerCase().includes(term) ||
      e.entity_type.toLowerCase().includes(term) ||
      (e.reason && e.reason.toLowerCase().includes(term))
    );
  });

  const formatJson = (str?: string) => {
    if (!str) return '—';
    try {
      return JSON.stringify(JSON.parse(str), null, 2);
    } catch {
      return str;
    }
  };

  const totalPages = totalCount ? Math.ceil(totalCount / pageSize) : 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">System Audit & Governance Trail</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Immutable, append-only record of all user operations, approvals, and transaction state changes
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={handleExport}
            disabled={exporting}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold shadow-xs transition-all disabled:opacity-50"
          >
            <Download className="w-3.5 h-3.5 text-slate-500" />
            <span>{exporting ? 'Exporting...' : 'Export Audit CSV'}</span>
          </button>
          <div className="flex items-center gap-2 text-xs font-mono text-emerald-700 bg-emerald-50 px-3 py-1.5 rounded-lg border border-emerald-200">
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
            <span>Append-Only Ledger</span>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3 bg-white p-4 rounded-xl border border-slate-200">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search within page by user, entity, notes..."
            className="w-full bg-slate-50 border border-slate-200 rounded-lg pl-9 pr-4 py-1.5 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500"
          />
        </div>

        <div className="flex items-center gap-2">
          <Calendar className="w-4 h-4 text-slate-400" />
          <input
            type="date"
            value={startDate}
            onChange={(e) => { setStartDate(e.target.value); setPage(1); }}
            className="bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-emerald-500"
            title="Start Date"
          />
          <span className="text-slate-400 text-xs">to</span>
          <input
            type="date"
            value={endDate}
            onChange={(e) => { setEndDate(e.target.value); setPage(1); }}
            className="bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-emerald-500"
            title="End Date"
          />
        </div>

        <select
          value={actionFilter}
          onChange={(e) => { setActionFilter(e.target.value); setPage(1); }}
          className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-emerald-500"
        >
          <option value="">All Actions</option>
          <option value="CREATE">CREATE</option>
          <option value="UPDATE">UPDATE</option>
          <option value="SUBMIT">SUBMIT</option>
          <option value="APPROVE">APPROVE</option>
          <option value="POST">POST</option>
          <option value="ISSUE">ISSUE</option>
          <option value="DECISION">DECISION</option>
          <option value="LOCK">LOCK</option>
          <option value="REOPEN">REOPEN</option>
          <option value="IMPORT">IMPORT</option>
          <option value="LOGIN">LOGIN</option>
          <option value="CHANGE_PASSWORD">CHANGE_PASSWORD</option>
          <option value="ADJUSTMENT">ADJUSTMENT</option>
          <option value="REVERSAL">REVERSAL</option>
          <option value="CANCEL">CANCEL</option>
          <option value="CALCULATE_COST">CALCULATE_COST</option>
          <option value="APPROVE_POLICY">APPROVE_POLICY</option>
        </select>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 font-semibold uppercase tracking-wider text-[11px]">
              <tr>
                <th className="py-3 px-4">Timestamp (UTC)</th>
                <th className="py-3 px-4">Actor</th>
                <th className="py-3 px-4">Role</th>
                <th className="py-3 px-4">Action</th>
                <th className="py-3 px-4">Entity Type</th>
                <th className="py-3 px-4">Reason / Notes</th>
                <th className="py-3 px-4 text-right">State Diff</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-400">
                    No audit records match the current criteria
                  </td>
                </tr>
              ) : (
                filtered.map((e) => (
                  <tr key={e.id} className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 px-4 font-mono text-[11px] text-slate-500">
                      {formatDate(e.timestamp, true)}
                    </td>
                    <td className="py-3 px-4 font-semibold text-slate-900">{e.actor_username}</td>
                    <td className="py-3 px-4 text-slate-600">{e.actor_role || 'SYSTEM'}</td>
                    <td className="py-3 px-4">
                      <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-slate-100 text-slate-800">
                        {e.action}
                      </span>
                    </td>
                    <td className="py-3 px-4 font-mono text-emerald-800">{e.entity_type}</td>
                    <td className="py-3 px-4 text-slate-600 truncate max-w-xs">{e.reason || '—'}</td>
                    <td className="py-3 px-4 text-right">
                      {(e.before_state || e.after_state) && (
                        <button
                          onClick={() => setSelectedEvent(e)}
                          className="px-2 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded text-[11px] font-medium inline-flex items-center gap-1"
                        >
                          <Eye className="w-3 h-3" />
                          <span>Inspect</span>
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination bar */}
        <div className="flex items-center justify-between px-4 py-3 bg-slate-50 border-t border-slate-200 text-xs text-slate-500">
          <div>
            Showing {filtered.length} records {totalCount !== null && `(Total: ${totalCount})`}
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1 || loading}
              className="p-1.5 rounded border border-slate-200 bg-white hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed"
              title="Previous Page"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="font-medium text-slate-700">
              Page {page} of {totalPages || 1}
            </span>
            <button
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page >= totalPages || loading}
              className="p-1.5 rounded border border-slate-200 bg-white hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed"
              title="Next Page"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {selectedEvent && (
        <Modal
          isOpen={!!selectedEvent}
          onClose={() => setSelectedEvent(null)}
          title={`Audit State Inspection: ${selectedEvent.action} ${selectedEvent.entity_type}`}
          maxWidth="3xl"
        >
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-2 bg-slate-50 p-3 rounded-xl border border-slate-200">
              <div>
                <span className="text-slate-400 block text-[11px]">Actor</span>
                <span className="font-semibold text-slate-900">{selectedEvent.actor_username} ({selectedEvent.actor_role})</span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">Audit Timestamp (IST)</span>
                <span className="font-mono text-slate-900 font-medium">{formatDate(selectedEvent.timestamp, true)}</span>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <span className="font-semibold text-slate-700 block mb-1">Before State:</span>
                <pre className="p-3 bg-slate-950 text-slate-300 rounded-xl text-[11px] font-mono overflow-x-auto max-h-60">
                  {formatJson(selectedEvent.before_state)}
                </pre>
              </div>

              <div>
                <span className="font-semibold text-emerald-800 block mb-1">After State:</span>
                <pre className="p-3 bg-slate-950 text-emerald-400 rounded-xl text-[11px] font-mono overflow-x-auto max-h-60">
                  {formatJson(selectedEvent.after_state)}
                </pre>
              </div>
            </div>

            <div className="flex justify-end pt-3">
              <button
                onClick={() => setSelectedEvent(null)}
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

