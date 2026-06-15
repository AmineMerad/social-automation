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
        <h1 className="text-xl font-semibold">Content Plans</h1>
        <p className="text-text-dim text-sm mt-1">Monthly content strategy</p>
      </div>

      {error && (
        <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-6">{error}</div>
      )}

      {loading ? (
        <div className="flex items-center justify-center h-48 text-text-dim">
          <span className="inline-block w-2 h-2 rounded-full bg-accent animate-pulse mr-2" /> Loading...
        </div>
      ) : plans.length === 0 ? (
        <div className="text-text-dim text-sm text-center py-16 border border-dashed border-border rounded-lg">No plans yet</div>
      ) : (
        <div className="space-y-2">
          {plans.map((plan) => (
            <Link
              key={plan.id}
              to={`/plans/${plan.id}`}
              className="flex items-center gap-4 bg-surface border border-border rounded-lg px-5 py-4 hover:bg-surface-2 transition-colors"
            >
              <span className="font-mono text-text-dim text-xs w-8 shrink-0">#{plan.id}</span>
              <div className="flex-1">
                <span className="text-sm font-medium">{plan.month}/{plan.year}</span>
              </div>
              <div className="flex gap-4 text-xs text-text-dim">
                <span>{plan.ideas_count} ideas</span>
                <span>{plan.approved_count} approved</span>
                <span>{plan.generated_count} generated</span>
              </div>
              <StatusBadge status={plan.status} />
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
