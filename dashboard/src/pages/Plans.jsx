import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import StatusBadge from '../components/StatusBadge';

export default function Plans() {
  const [plans, setPlans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.plans()
      .then((r) => setPlans(r.data))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="p-8 max-w-[960px]">
      <div className="mb-8">
        <div className="flex items-center gap-2">
          <span className="w-1.5 h-1.5 rounded-full bg-accent shadow-[0_0_6px_rgba(220,38,38,0.6)]" />
          <h1 className="text-xl font-semibold tracking-tight">Content Plans</h1>
        </div>
        <p className="text-text-dim text-sm mt-1.5 ml-[14px]">Monthly content strategy</p>
      </div>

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
