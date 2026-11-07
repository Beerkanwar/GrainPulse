import React from 'react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import {
  LayoutDashboard,
  Truck,
  Users,
  FlaskConical,
  Boxes,
  History,
  Factory,
  Gauge,
  Calculator,
  UploadCloud,
  FileCheck2,
  Wheat,
  X,
} from 'lucide-react';

interface NavItem {
  name: string;
  path: string;
  icon: React.ComponentType<{ className?: string }>;
  section?: string;
  roles?: string[];
}

const NAV_ITEMS: NavItem[] = [
  { name: 'Plant Overview', path: '/', icon: LayoutDashboard },

  // Procurement
  {
    name: 'Goods Receipts',
    path: '/receipts',
    icon: Truck,
    section: 'Procurement',
    roles: ['Administrator', 'Plant Head', 'Procurement Manager', 'Stores Manager', 'QC Manager', 'Finance Manager', 'Auditor'],
  },
  {
    name: 'Suppliers Master',
    path: '/suppliers',
    icon: Users,
    roles: ['Administrator', 'Plant Head', 'Procurement Manager', 'Stores Manager', 'QC Manager', 'Finance Manager', 'Auditor'],
  },

  // Quality
  {
    name: 'QC Sample Register',
    path: '/quality',
    icon: FlaskConical,
    section: 'Quality',
    roles: ['Administrator', 'Plant Head', 'QC Manager', 'Stores Manager', 'Procurement Manager', 'Finance Manager', 'Auditor'],
  },

  // Inventory
  {
    name: 'Stock Balances & Lots',
    path: '/inventory',
    icon: Boxes,
    section: 'Inventory',
    roles: ['Administrator', 'Plant Head', 'Stores Manager', 'Procurement Manager', 'Production Supervisor', 'Finance Manager', 'Auditor'],
  },
  {
    name: 'Movement Ledger',
    path: '/inventory/movements',
    icon: History,
    roles: ['Administrator', 'Plant Head', 'Stores Manager', 'Procurement Manager', 'Finance Manager', 'Auditor'],
  },

  // Production
  {
    name: 'Production Runs',
    path: '/production',
    icon: Factory,
    section: 'Manufacturing',
    roles: ['Administrator', 'Plant Head', 'Production Supervisor', 'Finance Manager', 'Auditor'],
  },

  // Utilities
  {
    name: 'Utility Readings',
    path: '/utilities',
    icon: Gauge,
    section: 'Utilities & Power',
    roles: ['Administrator', 'Plant Head', 'Utilities Operator', 'Finance Manager', 'Auditor'],
  },

  // Costing
  {
    name: 'Cost & Profitability',
    path: '/costing',
    icon: Calculator,
    section: 'Finance & Analytics',
    roles: ['Administrator', 'Plant Head', 'Finance Manager', 'Auditor'],
  },

  // Data & Governance
  {
    name: 'Data Import Engine',
    path: '/imports',
    icon: UploadCloud,
    section: 'Governance',
    roles: ['Administrator', 'Plant Head', 'Procurement Manager', 'Stores Manager', 'Finance Manager'],
  },
  {
    name: 'Audit Trail',
    path: '/audit',
    icon: FileCheck2,
    roles: ['Administrator', 'Plant Head', 'Finance Manager', 'Auditor'],
  },
];

interface SidebarProps {
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ mobileOpen, onCloseMobile }) => {
  const { hasAnyRole } = useAuth();

  const visibleItems = NAV_ITEMS.filter((item) => !item.roles || hasAnyRole(item.roles));

  return (
    <>
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          onClick={onCloseMobile}
          className="fixed inset-0 bg-slate-950/70 backdrop-blur-xs z-40 lg:hidden"
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed lg:static inset-y-0 left-0 z-50 w-64 bg-slate-900 text-slate-300 flex flex-col shrink-0 select-none border-r border-slate-800 transition-transform duration-200 ease-in-out ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        {/* Brand Header */}
        <div className="h-16 px-6 flex items-center justify-between border-b border-slate-800 bg-slate-950/40">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center text-white shadow-sm shadow-emerald-500/20">
              <Wheat className="w-5 h-5" />
            </div>
            <div>
              <span className="font-bold text-white text-base tracking-tight">GrainPulse</span>
              <span className="block text-[10px] text-emerald-400 font-mono tracking-wider font-semibold uppercase">
                BSAIPL v1.0
              </span>
            </div>
          </div>
          {/* Mobile close button */}
          <button
            onClick={onCloseMobile}
            className="lg:hidden p-1.5 text-slate-400 hover:text-white rounded-lg hover:bg-slate-800"
            aria-label="Close sidebar"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Navigation list */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {visibleItems.map((item, idx) => {
            const Icon = item.icon;
            return (
              <React.Fragment key={item.path}>
                {item.section && (
                  <div
                    className={`px-3 pb-1 text-[10px] font-bold tracking-wider text-slate-400 uppercase ${
                      idx !== 0 ? 'pt-4' : 'pt-1'
                    }`}
                  >
                    {item.section}
                  </div>
                )}
                <NavLink
                  to={item.path}
                  onClick={() => onCloseMobile?.()}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-medium transition-all ${
                      isActive
                        ? 'bg-emerald-500/15 text-emerald-400 font-semibold shadow-xs'
                        : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
                    }`
                  }
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <span>{item.name}</span>
                </NavLink>
              </React.Fragment>
            );
          })}
        </nav>

        {/* Footer info */}
        <div className="p-4 border-t border-slate-800 bg-slate-950/40 text-[11px] text-slate-400">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
              <span className="font-medium text-slate-300">Bokaro Plant Live</span>
            </div>
            <span className="text-[10px] font-mono text-emerald-400 font-semibold">Continuous</span>
          </div>
        </div>
      </aside>
    </>
  );
};

