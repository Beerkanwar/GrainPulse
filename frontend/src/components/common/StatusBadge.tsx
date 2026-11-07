import React from 'react';
import { CheckCircle2, Clock, AlertTriangle, XCircle, Lock, FileText } from 'lucide-react';

interface StatusBadgeProps {
  status: string;
  size?: 'sm' | 'md';
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, size = 'md' }) => {
  const norm = (status || '').toUpperCase();

  let bg = 'bg-slate-100 text-slate-700 border-slate-300';
  let Icon = FileText;
  let label = status;

  if (norm === 'POSTED' || norm === 'APPROVED' || norm === 'ACCEPTED' || norm === 'COMPLETE' || norm === 'COMMITTED') {
    bg = 'bg-emerald-50 text-emerald-700 border-emerald-300';
    Icon = CheckCircle2;
  } else if (norm === 'ACCEPTED_WITH_DEVIATION') {
    bg = 'bg-teal-50 text-teal-700 border-teal-300';
    Icon = CheckCircle2;
    label = 'Deviation Accepted';
  } else if (norm === 'SUBMITTED' || norm === 'QC_PENDING' || norm === 'PREVIEW_READY' || norm === 'PROVISIONAL') {
    bg = 'bg-amber-50 text-amber-700 border-amber-300';
    Icon = Clock;
    if (norm === 'QC_PENDING') label = 'QC Pending';
  } else if (norm === 'REJECTED' || norm === 'INCOMPLETE') {
    bg = 'bg-rose-50 text-rose-700 border-rose-300';
    Icon = XCircle;
  } else if (norm === 'LOCKED') {
    bg = 'bg-indigo-50 text-indigo-700 border-indigo-300';
    Icon = Lock;
  } else if (norm === 'DRAFT') {
    bg = 'bg-slate-100 text-slate-600 border-slate-200';
    Icon = FileText;
  }

  const px = size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-xs font-medium';

  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border ${bg} ${px}`}>
      <Icon className={size === 'sm' ? 'w-3 h-3' : 'w-3.5 h-3.5'} />
      <span>{label}</span>
    </span>
  );
};

