import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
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
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [runningJob, setRunningJob] = useState(null);

  const status = searchParams.get('status') || '';

  const load = () => {
    setLoading(true);
    api.leads({ status: status || undefined })
      .then((r) => setLeads(r.data))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, [status]);

  const runJob = (name, fn, done) => {
    setRunningJob(name);
    setError(null);
    fn()
      .then((r) => {
        done(r);
        load();
      })
      .catch((e) => setError(`${name} failed: ${e.message}`))
      .finally(() => setRunningJob(null));
  };

  const setFilter = (val) => {
    const next = new URLSearchParams(searchParams);
    if (val) next.set('status', val); else next.delete('status');
    setSearchParams(next);
  };

  return (
    <div className="p-8 max-w-[1400px]">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Leads</h1>
          <p className="text-text-dim text-sm mt-1">{leads.length} companies · {leads.filter((l) => l.fit_score >= 70).length} strong fits</p>
        </div>
        <div className="flex gap-2">
          <button
            disabled={runningJob}
            onClick={() => runJob('Discovery', () => api.discover(10), (r) => alert(`Researched ${r.data.length} new companies`))}
            className="bg-accent text-white rounded-lg px-4 py-2 text-sm font-medium hover:bg-accent/90 transition-colors disabled:opacity-50"
          >
            {runningJob === 'Discovery' ? 'Researching… (this takes a while)' : 'Find new leads'}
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
        <div className="text-center py-24 text-text-dim text-sm">
          No leads here yet — hit “Find new leads” to research real companies.
        </div>
      ) : (
        <div className="bg-surface border border-border rounded-xl overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-[10px] text-text-muted uppercase tracking-widest border-b border-border">
                <th className="px-4 py-3 font-medium">Company</th>
                <th className="px-4 py-3 font-medium">Score</th>
                <th className="px-4 py-3 font-medium">Contact</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Why</th>
              </tr>
            </thead>
            <tbody>
              {leads.map((l) => {
                const top = (l.fit_reasons || [])[0];
                return (
                  <tr key={l.id} className="border-b border-border last:border-0 hover:bg-surface-2 transition-colors">
                    <td className="px-4 py-3">
                      <Link to={`/leads/${l.id}`} className="text-text font-medium hover:text-accent transition-colors">{l.name}</Link>
                      <div className="text-[11px] text-text-muted mt-0.5">{l.domain}</div>
                    </td>
                    <td className="px-4 py-3"><ScoreBadge score={l.fit_score} /></td>
                    <td className="px-4 py-3">
                      <div className="text-text-dim">{l.contact_name || '—'}</div>
                      <div className="text-[11px] text-text-muted">{l.contact_title || ''}</div>
                    </td>
                    <td className="px-4 py-3"><LeadStatusBadge status={l.status} /></td>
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
