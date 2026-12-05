import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import { ScoreBadge, LeadStatusBadge } from '../components/lead/badges';

const STATUS_FILTERS = [
  ['', 'All'],
  ['qualified', 'Qualified'],
  ['awaiting_approval', 'Awaiting approval'],
  ['sent', 'Sent'],
  ['in_conversation', 'In conversation'],
  ['booked', 'Booked'],
  ['disqualified', 'Disqualified'],
];

export default function Leads() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [runningJob, setRunningJob] = useState(false);
  const [runState, setRunState] = useState(null);
  const [target, setTarget] = useState(30);

  const status = searchParams.get('status') || '';

  const load = () => {
    setLoading(true);
    api.leads({ status: status || undefined })
      .then((r) => setLeads(r.data))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, [status]);

  // live-run state + budget, polled while a run is going; leads refresh
  // silently during a live run so new companies appear as they're researched
  useEffect(() => {
    let timer = null;
    let stop = false;
    const silentLoad = () => {
      api.leads({ status: status || undefined })
        .then((r) => setLeads(r.data))
        .catch(() => {});
    };
    const poll = () => {
      if (stop) return;
      api.runState().then((r) => {
        setRunState(r.data);
        if (r.data.live_run) silentLoad();
        else load();
        timer = setTimeout(poll, r.data.live_run ? 5000 : 20000);
      }).catch(() => { timer = setTimeout(poll, 30000); });
    };
    poll();
    return () => { stop = true; clearTimeout(timer); };
  }, [status]);

  useEffect(() => {
    if (!runState?.live_run) load(); // a finished run means fresh leads to show
  }, [runState?.live_run]);

  const runJob = (label, fn, onDone) => {
    setRunningJob(label);
    setError(null);
    fn()
      .then(onDone)
      .catch((e) => setError(`${label}: ${e.message}`))
      .finally(() => {
        setRunningJob(false);
        load();
      });
  };

  const startDiscovery = () => {
    setRunningJob(true);
    setError(null);
    // the server owns the run: this returns immediately with a run_id,
    // and the polling loop (already active) shows progress from the ledger
    api.discover(target)
      .catch((e) => setError(`Discovery: ${e.message}`))
      .finally(() => setRunningJob(false));
  };

  const clearStale = () => {
    fetch('/api/leads/stale-run', { method: 'POST' })
      .then(() => api.runState().then((r) => setRunState(r.data)))
      .catch((e) => setError(`stale run: ${e.message}`));
  };

  const setFilter = (val) => {
    const next = new URLSearchParams(searchParams);
    if (val) next.set('status', val); else next.delete('status');
    setSearchParams(next);
  };

  const budget = runState?.budget;
  const budgetPct = budget ? Math.min(100, Math.round((budget.usage_usd / budget.limit_usd) * 100)) : null;

  return (
    <div className="p-8 max-w-[1400px]">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Leads</h1>
          <p className="text-text-dim text-sm mt-1">{leads.length} companies · {leads.filter((l) => l.fit_score >= 70).length} strong fits</p>
        </div>
        <div className="flex gap-2 items-center">
          <input
            type="number" min="1" max="100"
            value={target}
            onChange={(e) => setTarget(Math.max(1, parseInt(e.target.value) || 1))}
            disabled={runningJob}
            className="w-20 bg-surface border border-border rounded-lg px-3 py-2 text-sm text-text outline-none focus:border-accent transition-colors disabled:opacity-50"
            title="How many companies to research"
          />
          <button
            disabled={runningJob || !!runState?.live_run || (runState?.runs_left_today ?? 1) <= 0}
            onClick={startDiscovery}
            className="bg-accent text-white rounded-lg px-4 py-2 text-sm font-medium hover:bg-accent/90 transition-colors disabled:opacity-50"
            title={runState?.live_run ? 'A run is already in progress' : 'Research new companies'}
          >
            {runningJob ? 'Starting…' : runState?.live_run ? 'Agent running…' : 'Find new leads'}
          </button>
          <button
            disabled={runningJob}
            onClick={() => runJob('Qualify all', () => api.qualifyAll(), (r) => alert(`Scored ${r.data.length} leads`))}
            className="bg-surface border border-border text-text-dim rounded-lg px-4 py-2 text-sm hover:text-text hover:border-text-muted transition-colors disabled:opacity-50"
          >
            {runningJob === 'Qualify all' ? 'Scoring…' : 'Qualify all'}
          </button>
          <button
            disabled={runningJob}
            onClick={() => runJob('Draft all', () => api.draftAll(), (r) => alert(`Drafted ${r.data.filter((x) => x.draft_id).length} emails — review them`))}
            className="bg-surface border border-border text-text-dim rounded-lg px-4 py-2 text-sm hover:text-text hover:border-text-muted transition-colors disabled:opacity-50"
          >
            {runningJob === 'Draft all' ? 'Drafting…' : 'Draft emails'}
          </button>
        </div>
      </div>

      {runState && (
        <div className="mb-6 bg-surface border border-border rounded-xl p-4">
          {runState.live_run ? (
            <div className="flex items-center gap-3 text-sm">
              <span className="relative flex h-2.5 w-2.5">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green opacity-60"></span>
                <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-green"></span>
              </span>
              <span className="text-text">Agent live: researching up to {runState.live_run.target} companies</span>
              <span className="text-text-muted text-[12px]">started {new Date(runState.live_run.started_at).toLocaleTimeString()}</span>
              <span className="text-text-dim text-[12px]">· new leads appear below as they're researched</span>
            </div>
          ) : (
            <div className="flex items-center gap-4 text-[12px] flex-wrap">
              <span className="text-text-dim">
                Daily allowance: <span className="text-text">{runState.runs_left_today}</span> of {runState.max_runs_per_day} runs left
              </span>
              {budget && (
                <span className="text-text-dim flex items-center gap-2">
                  Apify credit: <span className={budgetPct >= 70 ? 'text-yellow' : 'text-text'}>${budget.usage_usd.toFixed(2)}</span> of ${budget.limit_usd.toFixed(2)}
                  <span className="w-28 h-1.5 bg-surface-2 rounded overflow-hidden inline-block">
                    <span className={`h-full ${budgetPct >= 70 ? 'bg-yellow' : 'bg-green'}`} style={{ width: `${budgetPct}%` }}></span>
                  </span>
                  <span className="text-text-muted">resets {budget.cycle_end?.slice(0, 10)}</span>
                </span>
              )}
              {runState.last_run && (
                <span className="text-text-muted ml-auto">
                  Last run: {runState.last_run.status}, {runState.last_run.leads_created} leads · {runState.last_run.finished_at ? new Date(runState.last_run.finished_at).toLocaleTimeString() : ''}
                </span>
              )}
              {runState.last_run?.status === 'error' && !runState.live_run && (
                <button onClick={clearStale} className="text-[11px] text-accent hover:underline" title="Mark a crashed run as finished (crash recovery)">
                  last run errored — clear it
                </button>
              )}
            </div>
          )}
        </div>
      )}

      <div className="flex gap-1.5 mb-6 flex-wrap">
        {STATUS_FILTERS.map(([val, label]) => (
          <button
            key={val}
            onClick={() => setFilter(val)}
            className={`px-3 py-1.5 rounded-lg text-[11px] font-medium tracking-wider uppercase transition-all ${
              status === val
                ? 'bg-accent text-white shadow-[0_0_12px_rgba(220,38,38,0.3)]'
                : 'bg-surface border border-border text-text-dim hover:text-text hover:border-text-muted'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {error && <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-6">{error}</div>}

      {loading ? (
        <div className="flex items-center justify-center h-48 text-text-dim text-sm">
          <span className="inline-block w-1.5 h-1.5 rounded-full bg-accent animate-pulse mr-2" /> Loading...
        </div>
      ) : leads.length === 0 ? (
        runState?.live_run ? (
          <div className="text-center py-24">
            <div className="flex items-center justify-center gap-3 text-sm text-text">
              <span className="relative flex h-2.5 w-2.5">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green opacity-60"></span>
                <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-green"></span>
              </span>
              Agent is researching — the first companies appear here as soon as their facts are in
            </div>
            <div className="text-text-muted text-[12px] mt-2">Typically a few minutes per batch (search → crawl → fact extraction)</div>
          </div>
        ) : (
          <div className="text-center py-24 text-text-dim text-sm">
            No leads here yet — set a target and hit “Find new leads” to research real companies.
          </div>
        )
      ) : (
        <div className="bg-surface border border-border rounded-xl overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-[10px] text-text-muted uppercase tracking-widest border-b border-border">
                <th className="px-4 py-3 font-medium">Company</th>
                <th className="px-4 py-3 font-medium">Score</th>
                <th className="px-4 py-3 font-medium">Contact</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Found via</th>
                <th className="px-4 py-3 font-medium">Why</th>
              </tr>
            </thead>
            <tbody>
              {leads.map((l) => {
                const top = (l.fit_reasons || [])[0];
                return (
                  <tr key={l.id} onClick={() => navigate(`/leads/${l.id}`)}
                    className="border-b border-border last:border-0 hover:bg-surface-2 transition-colors cursor-pointer"
                    title="Open the full lead — research, sources, draft">
                    <td className="px-4 py-3">
                      <Link to={`/leads/${l.id}`} onClick={(e) => e.stopPropagation()} className="text-text font-medium hover:text-accent transition-colors">{l.name}</Link>
                      <div className="text-[11px] text-text-muted mt-0.5">{l.domain}</div>
                    </td>
                    <td className="px-4 py-3"><ScoreBadge score={l.fit_score} /></td>
                    <td className="px-4 py-3">
                      <div className="text-text-dim">{l.contact_name || '—'}</div>
                      <div className="text-[11px] text-text-muted">{l.contact_title || ''}</div>
                    </td>
                    <td className="px-4 py-3"><LeadStatusBadge status={l.status} /></td>
                    <td className="px-4 py-3">
                      <div className="text-[12px] text-text-dim max-w-[220px] truncate"
                        title={l.source_of_truth || ''}>
                        {l.source_of_truth
                          ? <>“{l.source_of_truth}”</>
                          : <span className="text-text-muted">—</span>}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      {top ? (
                        <div className="text-[12px] text-text-dim max-w-[380px] truncate">{top.reason}</div>
                      ) : (
                        <span className="text-text-muted text-[12px]">{l.disqualification_note || '—'}</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
