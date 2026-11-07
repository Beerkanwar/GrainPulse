import React from 'react';
import { useAuth } from '@/context/AuthContext';
import { Building2, Calendar, User, LogOut, CheckCircle, ShieldCheck, Menu } from 'lucide-react';

interface HeaderProps {
  onToggleMobileSidebar?: () => void;
}

export const Header: React.FC<HeaderProps> = ({ onToggleMobileSidebar }) => {
  const { user, logout, selectedPeriod, setSelectedPeriod } = useAuth();

  return (
    <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between sticky top-0 z-40 shadow-xs">
      {/* Left: Mobile hamburger & Plant & Operating Status */}
      <div className="flex items-center gap-3">
        <button
          onClick={onToggleMobileSidebar}
          className="lg:hidden p-2 text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded-lg transition-colors"
          aria-label="Toggle navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="flex items-center gap-2.5 px-3 py-1.5 bg-slate-50 border border-slate-200 rounded-lg">
          <Building2 className="w-4 h-4 text-emerald-600" />
          <span className="text-sm font-semibold text-slate-800">Bokaro Plant</span>
          <span className="text-xs text-slate-400 font-mono hidden sm:inline">| BSAIPL</span>
          <span className="inline-flex items-center gap-1 ml-1 px-1.5 py-0.5 rounded text-[10px] font-semibold bg-emerald-100 text-emerald-800">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
            ACTIVE
          </span>
        </div>

        {/* Period Selector */}
        <div className="hidden md:flex items-center gap-2 text-xs font-medium text-slate-600">
          <Calendar className="w-4 h-4 text-slate-400" />
          <span className="hidden lg:inline">Period:</span>
          <select
            value={selectedPeriod}
            onChange={(e) => setSelectedPeriod(e.target.value)}
            className="bg-slate-50 border border-slate-200 rounded-md px-2.5 py-1 text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500"
          >
            <option value="last_30_days">Last 30 Days</option>
            <option value="current_month">Current Month</option>
            <option value="last_60_days">Last 60 Days</option>
            <option value="prev_month_locked">Previous Month (Locked Close)</option>
          </select>
        </div>
      </div>

      {/* Right: User Role & Actions */}
      <div className="flex items-center gap-4">
        <div className="hidden sm:flex items-center gap-2 text-xs text-slate-500 border-r border-slate-200 pr-4">
          <ShieldCheck className="w-4 h-4 text-emerald-600" />
          <span>Formulas v1.0 (Decimal Strict)</span>
        </div>

        {user && (
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-full bg-slate-900 text-emerald-400 font-bold text-xs flex items-center justify-center border border-slate-700 shadow-xs">
              {user.username.slice(0, 2).toUpperCase()}
            </div>
            <div className="text-right">
              <div className="text-xs font-semibold text-slate-800">{user.full_name}</div>
              <div className="flex items-center justify-end gap-1 text-[10px] text-slate-500 font-medium">
                <span className="inline-block w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
                <span>{user.roles && user.roles.length > 0 ? user.roles.map(r => r.name).join(', ') : 'User'}</span>
              </div>
            </div>

            <button
              onClick={logout}
              title="Sign Out of Console"
              className="p-2 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-xl transition-all"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        )}
      </div>
    </header>
  );
};

