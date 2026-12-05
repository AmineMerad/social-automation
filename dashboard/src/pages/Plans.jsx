import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import StatusBadge from '../components/StatusBadge';

export default function Plans() {
  const [plans, setPlans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState(() => {
    const now = new Date();
    return { year: now.getFullYear(), month: now.getMonth() + 2, propose: true, count: 6 };
  });

  const reload = () => api.plans().then((r) => setPlans(r.data));

  useEffect(() => {
    reload().catch((e) => setError(e.message)).finally(() => setLoading(false));
  }, []);

  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December'];

  const createPlan = async () => {
    setBusy(true);
    setError(null);
    try {
      const r = await api.createPlan({
        year: Number(form.year),
        month: Number(form.month),
        propose_count: form.propose ? Number(form.count) || 6 : 0,
      });
      await reload().catch(() => {});
      navigate(`/plans/${r.data.id}`);
    } catch (e) {
      setError(e.message);
    } finally { setBusy(false); }
  };

  return (
    <div className="p-8 max-w-[960px]">
      <div className="mb-8 flex items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="w-1.5 h-1.5 rounded-full bg-accent shadow-[0_0_6px_rgba(220,38,38,0.6)]" />
            <h1 className="text-xl font-semibold tracking-tight">Content Plans</h1>
          </div>
          <p className="text-text-dim text-sm mt-1.5 ml-[14px]">Monthly content strategy — the agent proposes, your team votes</p>
        </div>
        <button onClick={() => setCreating(!creating)} className="shrink-0 bg-accent text-white text-sm px-4 py-2 rounded-lg hover:bg-accent-dim transition-all shadow-[0_0_12px_rgba(185,79,59,0.25)]">
          {creating ? 'Close' : '+ New plan'}
        </button>
      </div>

      {creating && (
        <div className="bg-surface border border-border rounded-lg p-5 mb-6 space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <label className="block">
              <span className="text-[11px] uppercase tracking-widest text-text-muted block mb-1.5">Month</span>
              <select value={form.month} onChange={(e) => setForm({ ...form, month: e.target.value })}
                className="w-full bg-bg border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent transition-colors">
                {MONTHS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
              </select>
            </label>
            <label className="block">
              <span className="text-[11px] uppercase tracking-widest text-text-muted block mb-1.5">Year</span>
              <input type="number" value={form.year} onChange={(e) => setForm({ ...form, year: e.target.value })}
                className="w-full bg-bg border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent transition-colors" />
            </label>
          </div>
          <label className="flex items-center gap-2 text-sm text-text-dim cursor-pointer">
            <input type="checkbox" checked={form.propose} onChange={(e) => setForm({ ...form, propose: e.target.checked })}
              className="accent-accent" />
            Propose ideas with AI right away
          </label>
          {form.propose && (
            <label className="block">
              <span className="text-[11px] uppercase tracking-widest text-text-muted block mb-1.5">How many ideas</span>
              <input type="number" min="1" max="15" value={form.count}
                onChange={(e) => setForm({ ...form, count: e.target.value })}
                className="w-24 bg-bg border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent transition-colors" />
            </label>
          )}
          <button onClick={createPlan} disabled={busy}
            className="bg-accent text-white text-sm px-5 py-2 rounded-lg hover:bg-accent-dim transition-all disabled:opacity-50">
            {busy ? 'Working…' : 'Create plan'}
          </button>
          <p className="text-[11px] text-text-muted">If a plan for this month already exists, it opens instead of duplicating.</p>
        </div>
      )}

      {error && (
        <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-6">
          <span className="inline-flex items-center gap-2">
            <svg className="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><line x1="12" y1="8" x2="12" y2="12" /><line x1="12" y1="16" x2="12.01" y2="16" /></svg>
            {error}
          </span>
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center h-48 text-text-dim text-sm">
          <span className="inline-block w-1.5 h-1.5 rounded-full bg-accent animate-pulse mr-2" /> Loading...
        </div>
      ) : plans.length === 0 ? (
        <div className="text-text-dim text-sm text-center py-16 border border-dashed border-border rounded-lg">No plans yet</div>
      ) : (
        <div className="space-y-1.5">
          {plans.map((plan) => (
            <Link
              key={plan.id}
              to={`/plans/${plan.id}`}
              className="flex items-center gap-4 bg-surface border border-border rounded-lg px-5 py-4 hover:bg-surface-2 hover:border-accent/20 transition-all group"
            >
              <span className="font-mono text-text-dim text-xs w-8 shrink-0">#{plan.id}</span>
              <div className="flex-1">
                <span className="text-sm font-medium">{plan.month}/{plan.year}</span>
              </div>
              <div className="flex items-center gap-4 text-xs text-text-dim">
                <span>{plan.ideas_count} <span className="text-text-muted">ideas</span></span>
                <span>{plan.approved_count} <span className="text-text-muted">approved</span></span>
                <span>{plan.generated_count} <span className="text-text-muted">generated</span></span>
              </div>
              <StatusBadge status={plan.status} />
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
