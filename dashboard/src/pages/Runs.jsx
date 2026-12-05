import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import { LeadStatusBadge } from '../components/lead/badges';

/** Run history — every agent run, what it found, and what it cost. */
export default function Runs() {
  const [runs, setRuns] = useState([]);
  const [detail, setDetail] = useState(null); // expanded run's full data
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const [searchParams] = useSearchParams();

  const load = () => {
    api.runs()
      .then((r) => setRuns(r.data))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, []);

  // deep link: /runs?run=N expands that run (used from a lead's provenance link)
  useEffect(() => {
    const runId = searchParams.get('run');
    if (runId) {
      fetch(`/api/runs/${runId}`).then((r) => r.json()).then((r) => setDetail(r.data)).catch(() => {});
    }
  }, [searchParams]);

  const toggleDetail = (id) => {
    if (detail?.id === id) { setDetail(null); return; }
    setBusyId(id);
    fetch(`/api/runs/${id}`).then((r) => r.json()).then((r) => setDetail(r.data))
      .catch((e) => setError(e.message))
      .finally(() => setBusyId(null));
  };

  const clearStale = () => {
    fetch('/api/runs/stale-clear', { method: 'POST' })
      .then(() => load())
      .catch((e) => setError(e.message));
  };

  const fmtDuration = (start, end) => {
    if (!start || !end) return '—';
    const s = Math.round((new Date(end) - new Date(start)) / 1000);
    return s >= 60 ? `${Math.floor(s / 60)}m ${s % 60}s` : `${s}s`;
  };

  const STATUS_STYLE = {
    done: 'text-green border-green/30 bg-green/5',
    error: 'text-accent border-accent/30 bg-accent/5',
    running: 'text-blue border-blue/30 bg-blue/5',
  };

  return (
    <div className="p-8 max-w-[1200px]">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Run history</h1>
          <p className="text-text-dim text-sm mt-1">
            Every agent run: what it searched, what it found, what it cost.
          </p>
        </div>
      </div>

      {error && <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-6">{error}</div>}

      {loading ? (
        <div className="flex items-center justify-center h-48 text-text-dim text-sm">
          <span className="inline-block w-1.5 h-1.5 rounded-full bg-accent animate-pulse mr-2" /> Loading...
        </div>
      ) : runs.length === 0 ? (
        <div className="text-center py-24 text-text-dim text-sm">
          No runs yet — the first discovery run lands here with its full funnel.
        </div>
      ) : (
        <div className="space-y-3">
          {runs.map((r) => (
            <div key={r.id} className="bg-surface border border-border rounded-xl overflow-hidden">
              <button
                onClick={() => toggleDetail(r.id)}
                className="w-full text-left px-5 py-4 hover:bg-surface-2 transition-colors"
              >
                <div className="flex items-center gap-3 flex-wrap">
                  <span className={`text-[11px] border rounded px-2 py-0.5 ${STATUS_STYLE[r.status] || 'text-text-dim border-border bg-surface-2'}`}>
                    {r.status}
                  </span>
                  <span className="text-text font-medium text-sm">Run #{r.id}</span>
                  <span className="text-text-muted text-[12px]">
                    {new Date(r.started_at).toLocaleString()} · {fmtDuration(r.started_at, r.finished_at)}
                  </span>
                  <span className="text-text-dim text-[12px] ml-auto">
                    funnel: {r.candidates} found → {r.researched} researched → {r.qualified} qualified → {r.drafted} drafted
                  </span>
                </div>
                {r.error && <div className="text-accent text-[12px] mt-1.5 truncate">⚠ {r.error}</div>}
              </button>

              {detail?.id === r.id && (
                <div className="border-t border-border p-5 grid grid-cols-1 lg:grid-cols-2 gap-6">
                  <div>
                    <h3 className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-2">Agent steps</h3>
                    <ol className="space-y-1.5">
                      {(detail.events || []).map((e, i) => (
                        <li key={i} className="text-[12px] text-text-dim flex gap-2">
                          <span className="text-text-muted">{i + 1}.</span>{e}
                        </li>
                      ))}
                      {(detail.events || []).length === 0 && <li className="text-text-muted text-[12px]">no events recorded</li>}
                    </ol>

                    <h3 className="text-[10px] text-text-muted uppercase tracking-widest font-medium mt-5 mb-2">Cost snapshot</h3>
                    <div className="text-[12px] text-text-dim space-y-1">
                      <div>Apify credit before: ${(detail.summary?.budget_before?.usage_usd ?? 0).toFixed(2)} of ${(detail.summary?.budget_before?.limit_usd ?? 0).toFixed(2)}</div>
                      <div>Apify credit after: ${(detail.summary?.budget_after?.usage_usd ?? 0).toFixed(2)} of ${(detail.summary?.budget_after?.limit_usd ?? 0).toFixed(2)}</div>
                      <div>
                        <span className="text-text">This run cost: ${((
                          (detail.summary?.budget_after?.usage_usd ?? 0) -
                          (detail.summary?.budget_before?.usage_usd ?? 0)
                        )).toFixed(2)}</span>
                      </div>
                    </div>
                  </div>

                  <div>
                    <h3 className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-2">
                      Companies found ({(detail.leads || []).length})
                    </h3>
                    {(detail.leads || []).length === 0 ? (
                      <p className="text-text-muted text-[12px]">No leads survived fact extraction from this run.</p>
                    ) : (
                      <ul className="space-y-2">
                        {detail.leads.map((l) => (
                          <li key={l.id}>
                            <Link to={`/leads/${l.id}`} className="flex items-center gap-2 text-sm hover:bg-surface-2 rounded-lg px-2 py-1.5 -mx-2 transition-colors">
                              <span className="text-text font-medium">{l.name}</span>
                              <span className="text-text-muted text-[11px]">{l.domain}</span>
                              {l.fit_score !== null && <span className="text-[11px] text-text-dim ml-auto">score {l.fit_score}</span>}
                              <LeadStatusBadge status={l.status} />
                            </Link>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {runs.some((r) => r.status === 'running') && (
        <div className="mt-4 text-[11px] text-text-muted">
          A run is still marked live — if it crashed,{' '}
          <button onClick={clearStale} className="text-accent hover:underline">clear it here</button>.
        </div>
      )}
    </div>
  );
}
