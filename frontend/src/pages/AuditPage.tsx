import React, { useEffect, useState } from 'react';
import { apiRequest } from '@/api/client';
import { Modal } from '@/components/common/Modal';
import { FileCheck2, Search, Filter, ShieldCheck, Eye } from 'lucide-react';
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
  const [selectedEvent, setSelectedEvent] = useState<AuditEvent | null>(null);

  const loadEvents = async () => {
    try {
      setLoading(true);
      const data = await apiRequest<AuditEvent[]>('/audit-events');
      setEvents(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadEvents();
  }, []);

  const filtered = events.filter((e) => {
    const matchesSearch =
      e.actor_username.toLowerCase().includes(search.toLowerCase()) ||
      e.entity_type.toLowerCase().includes(search.toLowerCase()) ||
      (e.reason && e.reason.toLowerCase().includes(search.toLowerCase()));
    const matchesAction = actionFilter ? e.action === actionFilter : true;
    return matchesSearch && matchesAction;
  });

  const formatJson = (str?: string) => {
    if (!str) return '—';
    try {
      return JSON.stringify(JSON.parse(str), null, 2);
    } catch {
      return str;
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-xl border border-slate-200 shadow-xs">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">System Audit & Governance Trail</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Immutable, append-only record of all user operations, approvals, and transaction state changes
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs font-mono text-emerald-700 bg-emerald-50 px-3 py-1.5 rounded-lg border border-emerald-200">
          <ShieldCheck className="w-4 h-4 text-emerald-600" />
          <span>Append-Only Immutable Ledger</span>
        </div>
      </div>

      <div className="flex flex-col sm:flex-row items-center gap-3 bg-white p-4 rounded-xl border border-slate-200">
        <div className="relative flex-1 w-full">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by actor username, entity type, reason..."
            className="w-full bg-slate-50 border border-slate-200 rounded-lg pl-9 pr-4 py-1.5 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500"
          />
        </div>

        <select
          value={actionFilter}
          onChange={(e) => setActionFilter(e.target.value)}
          className="bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-emerald-500 w-full sm:w-auto"
        >
          <option value="">All Actions</option>
          <option value="CREATE">CREATE</option>
          <option value="SUBMIT">SUBMIT</option>
          <option value="APPROVE">APPROVE</option>
          <option value="POST">POST</option>
          <option value="ISSUE">ISSUE</option>
          <option value="DECISION">DECISION</option>
          <option value="LOCK">LOCK</option>
          <option value="IMPORT">IMPORT</option>
          <option value="LOGIN">LOGIN</option>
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
              {filtered.map((e) => (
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
              ))}
            </tbody>
          </table>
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

