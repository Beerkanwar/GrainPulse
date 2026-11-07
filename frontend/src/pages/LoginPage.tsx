import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '@/context/AuthContext';
import { apiRequest } from '@/api/client';
import { Wheat, Lock, User as UserIcon, ArrowRight, ShieldCheck } from 'lucide-react';

const DEMO_USERS = [
  { label: 'Administrator', username: 'admin', role: 'Full System Admin' },
  { label: 'Plant Head', username: 'planthead', role: 'Operations & Approvals' },
  { label: 'Finance Manager', username: 'finance', role: 'Costing, Policies & Period Lock' },
  { label: 'Procurement Manager', username: 'procurement', role: 'Suppliers & Goods Receipts' },
  { label: 'Stores Manager', username: 'stores', role: 'Weighbridge & Stock Ledger' },
  { label: 'QC Manager', username: 'qc', role: 'Laboratory & Release' },
  { label: 'Production Supervisor', username: 'production', role: 'Shift Inputs & Outputs' },
  { label: 'Utilities Operator', username: 'utilities', role: 'Energy & Water Readings' },
  { label: 'Auditor', username: 'auditor', role: 'Read-only Audit Log' },
];

export const LoginPage: React.FC = () => {
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('admin123');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const { login } = useAuth();
  const navigate = useNavigate();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const data = await apiRequest<{ access_token: string; user: any }>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });

      login(data.access_token, data.user);
      navigate('/');
    } catch (err: any) {
      setError(err.message || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  const selectDemoUser = (uName: string) => {
    setUsername(uName);
    if (uName === 'admin') setPassword('admin123');
    else if (uName === 'planthead') setPassword('planthead123');
    else if (uName === 'finance') setPassword('finance123');
    else if (uName === 'procurement') setPassword('procure123');
    else if (uName === 'stores') setPassword('stores123');
    else if (uName === 'qc') setPassword('qc123');
    else if (uName === 'production') setPassword('prod123');
    else if (uName === 'utilities') setPassword('util123');
    else if (uName === 'auditor') setPassword('audit123');
  };

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col justify-center items-center p-6 text-slate-100">
      <div className="w-full max-w-md">
        {/* Brand header */}
        <div className="text-center mb-8">
          <div className="inline-flex w-14 h-14 rounded-2xl bg-gradient-to-br from-emerald-500 to-teal-600 items-center justify-center text-white shadow-xl shadow-emerald-500/20 mb-4">
            <Wheat className="w-8 h-8" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white">GrainPulse</h1>
          <p className="text-xs text-slate-400 mt-1">
            Bokaro Spirits & Allied Industries Pvt. Ltd. (BSAIPL)
          </p>
          <div className="inline-flex items-center gap-1.5 mt-2 px-2.5 py-0.5 rounded-full bg-slate-800 border border-slate-700 text-[11px] text-slate-300">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
            <span>Distillery Profitability & Yield Intelligence</span>
          </div>
        </div>

        {/* Login form card */}
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl">
          <form onSubmit={handleLogin} className="space-y-4">
            {error && (
              <div className="p-3 bg-rose-500/10 border border-rose-500/30 rounded-lg text-rose-400 text-xs">
                {error}
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">
                Username
              </label>
              <div className="relative">
                <UserIcon className="w-4 h-4 text-slate-500 absolute left-3 top-3" />
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl pl-9 pr-4 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 font-mono"
                  placeholder="e.g. admin"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-500 absolute left-3 top-3" />
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl pl-9 pr-4 py-2 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:border-emerald-500 focus:ring-1 focus:ring-emerald-500 font-mono"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full mt-2 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white font-medium py-2.5 px-4 rounded-xl text-sm transition-all flex items-center justify-center gap-2 shadow-lg shadow-emerald-600/20 disabled:opacity-50"
            >
              <span>{loading ? 'Authenticating...' : 'Sign In to Plant Console'}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </form>

          {/* Quick Demo Switcher */}
          <div className="mt-6 pt-5 border-t border-slate-800/80">
            <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block mb-2.5">
              Select Demo Role (1-Click Fill)
            </span>
            <div className="grid grid-cols-2 gap-1.5 text-xs">
              {DEMO_USERS.map((u) => (
                <button
                  key={u.username}
                  type="button"
                  onClick={() => selectDemoUser(u.username)}
                  className={`text-left p-2 rounded-lg border transition-all text-[11px] ${
                    username === u.username
                      ? 'bg-emerald-950/40 border-emerald-500/50 text-emerald-300 font-medium'
                      : 'bg-slate-950/60 border-slate-800/60 text-slate-400 hover:text-slate-200 hover:bg-slate-800/40'
                  }`}
                >
                  <div className="font-semibold truncate">{u.label}</div>
                  <div className="text-[10px] text-slate-500 truncate">{u.role}</div>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="text-center mt-6 text-xs text-slate-500">
          BSAIPL Bokaro Distillery &bull; Confidential Management Intelligence
        </div>
      </div>
    </div>
  );
};

