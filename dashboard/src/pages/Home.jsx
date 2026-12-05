import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';

/**
 * GTM overview — the home surface: where every pipeline stands,
 * what needs a human today, and the entry actions.
 */
export default function Home() {
  const [leads, setLeads] = useState([]);
  const [threads, setThreads] = useState([]);
  const [drafts, setDrafts] = useState([]);
  const [calls, setCalls] = useState([]);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = () => {
    Promise.all([
      api.leads(), api.threads(), api.pendingDrafts(), api.bookedCalls(),
    ])
      .then(([l, t, d, c]) => {
        setLeads(l.data); setThreads(t.data); setDrafts(d.data); setCalls(c.data);
      })
      .catch((e) => setError(e.message));
  };
  useEffect(load, []);

  const runJob = (name, fn, done) => {
    setBusy(true);
    fn().then(done).catch((e) => setError(`${name}: ${e.message}`)).finally(() => setBusy(false));
  };

  const count = (pred) => leads.filter(pred).length;
  const needsHuman = threads.filter((t) => t.needs_human);
  const booked = calls.filter((c) => c.status === 'booked');

  return (
    <div className="p-8 max-w-[1200px]">
      <div className="mb-6">
        <h1 className="text-xl font-semibold tracking-tight">GTM overview</h1>
        <p className="text-text-dim text-sm mt-1">
          One platform: research and qualify leads, draft and send outreach, answer replies, book calls — and run Ledgerwise's own content.
        </p>
      </div>

      {error && <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-6">{error}</div>}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <Stat label="Leads" value={leads.length} sub={`${count((l) => l.fit_score >= 70)} strong fits`} to="/leads" />
        <Stat label="Awaiting review" value={drafts.length} sub="first emails" to="/review" alert={drafts.length > 0} />
        <Stat label="Needs you" value={needsHuman.length} sub="threads handed to a human" to="/conversations" alert={needsHuman.length > 0} />
        <Stat label="Booked calls" value={booked.length} sub="via Cal.com" to="/calls" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-surface border border-border rounded-xl p-5">
          <h2 className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-3">Run a pipeline</h2>
          <div className="space-y-2">
            <button
              disabled={busy}
              onClick={() => runJob('Discover', () => api.discover(10), () => { setError(null); load(); })}
              className="w-full text-left bg-surface-2 border border-border rounded-lg px-4 py-3 text-sm text-text-dim hover:text-text hover:border-text-muted transition-colors disabled:opacity-50"
            >
              <span className="text-text font-medium">Find new leads</span>
              <span className="block text-[12px] text-text-muted mt-0.5">Firecrawl research → sourced facts → scores → drafts in review</span>
            </button>
            <button
              disabled={busy}
              onClick={() => runJob('Content', () => api.proposeIdeas(1, { count: 6 }), () => { setError(null); load(); })}
              className="w-full text-left bg-surface-2 border border-border rounded-lg px-4 py-3 text-sm text-text-dim hover:text-text hover:border-text-muted transition-colors disabled:opacity-50"
            >
              <span className="text-text font-medium">Propose content ideas</span>
              <span className="block text-[12px] text-text-muted mt-0.5">LinkedIn/X/IG/TikTok ideas for Ledgerwise, waiting for team votes</span>
            </button>
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-5">
          <h2 className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-3">Needs a human today</h2>
          {needsHuman.length === 0 ? (
            <p className="text-text-dim text-sm">Nothing flagged. The agent is handling its threads within the rules.</p>
          ) : (
            <ul className="space-y-2">
              {needsHuman.slice(0, 5).map((t) => (
                <li key={t.id}>
                  <Link to="/conversations" className="block bg-surface-2 border border-accent/30 rounded-lg px-4 py-2.5 text-sm hover:bg-accent/5 transition-colors">
                    <span className="text-text font-medium">{t.lead_name}</span>
                    <span className="block text-[12px] text-accent mt-0.5 truncate">{t.handoff_reason || 'flagged for review'}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}

function Stat({ label, value, sub, to, alert }) {
  return (
    <Link to={to} className="bg-surface border border-border rounded-xl p-5 block hover:border-text-muted transition-colors">
      <div className="text-[10px] text-text-muted uppercase tracking-widest font-medium">{label}</div>
      <div className={`text-3xl font-semibold mt-2 ${alert ? 'text-accent' : 'text-text'}`}>{value}</div>
      <div className="text-[11px] text-text-muted mt-1">{sub}</div>
    </Link>
  );
}
