import { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api } from '../api/client';
import { ScoreBadge, LeadStatusBadge } from '../components/lead/badges';
import DraftEditor from '../components/lead/DraftEditor';

export default function LeadDetail() {
  const { id } = useParams();
  const [lead, setLead] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState(null);
  const [draft, setDraft] = useState(null);
  const [contactEmail, setContactEmail] = useState('');
  const [savingEmail, setSavingEmail] = useState(false);

  const load = () => {
    api.lead(id)
      .then((r) => {
        setLead(r);
        setContactEmail(r.contact_email || '');
        const pending = (r.drafts || []).find((d) => d.status === 'draft');
        setDraft(pending || null);
      })
      .catch((e) => setError(e.message));
  };
  useEffect(load, [id]);

  const act = (fn, message) => {
    setBusy(true);
    setError(null);
    fn()
      .then(() => { setNotice(message); load(); })
      .catch((e) => setError(e.message))
      .finally(() => setBusy(false));
  };

  const saveEmail = () => {
    setSavingEmail(true);
    // stored via a light PATCH endpoint
    fetch(`/api/leads/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ contact_email: contactEmail }),
    })
      .then((r) => { if (!r.ok) throw new Error('save failed'); setNotice('Contact email saved'); load(); })
      .catch((e) => setError(e.message))
      .finally(() => setSavingEmail(false));
  };

  const approveDraft = (d, edited) => {
    act(() => api.approveDraft(d.id, edited), 'Approved — email sent');
  };
  const rejectDraft = (d) => {
    const note = window.prompt('Why reject this draft? (helps improve the next one)');
    if (note === null) return;
    act(() => api.rejectDraft(d.id, { note }), 'Draft rejected');
  };

  if (error && !lead) {
    return <div className="p-8 text-accent text-sm">{error}</div>;
  }
  if (!lead) {
    return <div className="p-8 text-text-dim text-sm">Loading…</div>;
  }

  const TRAIL_STYLE = {
    research: 'bg-surface-2 text-text-muted border-border',
    qualify: 'bg-surface-2 text-text-muted border-border',
    draft: 'bg-surface-2 text-text-muted border-border',
    classify: 'bg-blue/10 text-blue border-blue/30',
    blocklist: 'bg-accent/10 text-accent border-accent/30',
    handoff: 'bg-yellow/10 text-yellow border-yellow/30',
    booking: 'bg-green/10 text-green border-green/30',
    reply: 'bg-blue/10 text-blue border-blue/30',
  };

  // Journey stages: how research became an email, a conversation, a call.
  // Each stage renders only when its record exists — the chain is the point.
  const draftsSent = (lead.drafts || []).filter((d) => ['approved', 'sent'].includes(d.status));
  const classifyEvents = (lead.events || []).filter((e) => e.type === 'classify');
  const booked = lead.booked_calls || [];
  const journey = [
    {
      label: 'Researched',
      done: (lead.facts || []).length > 0,
      detail: `${(lead.facts || []).length} sourced facts`
        + (lead.discovery_run_id ? ` · via Run #${lead.discovery_run_id}` : ''),
    },
    {
      label: 'First email sent',
      done: draftsSent.length > 0,
      detail: draftsSent.length
        ? `${draftsSent.length} sent — subject “${draftsSent[0].subject || '(no subject)'}”`
        : (lead.drafts || []).some((d) => d.status === 'draft')
          ? 'draft awaiting approval'
          : 'not sent yet',
    },
    {
      label: 'Prospect replies handled',
      done: classifyEvents.length > 0,
      detail: classifyEvents.length
        ? classifyEvents.slice(0, 3).map((e) => (e.summary || '').replace(/ \(confidence.*\)/, '')).join(' · ')
        : 'no replies yet',
    },
    {
      label: 'Call booked',
      done: booked.length > 0,
      detail: booked.length
        ? booked.map((c) => `${c.title || 'Intro call'} · ${c.start_time ? new Date(c.start_time).toLocaleString() : ''}`
            + (c.calcom_booking_uid ? ` · cal.com/booking/${c.calcom_booking_uid}` : ''))
        : 'no call booked yet',
    },
  ];

  return (
    <div className="p-8 max-w-[1100px]">
      <Link to="/leads" className="text-text-dim text-[12px] hover:text-text transition-colors">← All leads</Link>

      <div className="flex items-start justify-between mt-3 mb-6">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">{lead.name}</h1>
          <div className="text-text-dim text-sm mt-1 flex items-center gap-3">
            <a href={lead.website_url} target="_blank" rel="noreferrer" className="hover:text-text transition-colors">{lead.domain}</a>
            <LeadStatusBadge status={lead.status} />
          </div>
          {lead.source_of_truth && (
            <div className="text-[12px] text-text-muted mt-2">
              Found via the search: <span className="text-text-dim italic">“{lead.source_of_truth}”</span>
              {lead.discovery_run_id && (
                <Link to={`/runs?run=${lead.discovery_run_id}`}
                  className="ml-2 text-blue hover:underline">
                  Run #{lead.discovery_run_id} in Run history →
                </Link>
              )}
            </div>
          )}
        </div>
        <div className="flex items-center gap-4">
          <div className="text-right">
            <div className="text-[10px] text-text-muted uppercase tracking-widest">Fit score</div>
            <div className="mt-1"><ScoreBadge score={lead.fit_score} /></div>
          </div>
        </div>
      </div>

      {notice && <div className="bg-green/10 border border-green/30 text-green text-sm rounded-lg px-4 py-3 mb-4">{notice}</div>}
      {error && <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-4">{error}</div>}

      {lead.score_rationale && (
        <div className="text-text-dim text-sm mb-6">{lead.score_rationale}</div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-[1fr_1.2fr] gap-6">
        {/* left: research + reasons */}
        <div className="space-y-6">
          <section className="bg-surface border border-border rounded-xl p-5">
            <h2 className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-3">Why this score</h2>
            {(lead.fit_reasons || []).length === 0 ? (
              <p className="text-text-dim text-sm">Not scored yet.
                <button disabled={busy} onClick={() => act(() => api.qualifyLead(lead.id), 'Scored')} className="ml-2 text-blue hover:underline">Qualify now</button>
              </p>
            ) : (
              <ul className="space-y-3">
                {lead.fit_reasons.map((r, i) => (
                  <li key={i} className="text-sm leading-relaxed">
                    <span className="text-text">{r.reason}</span>
                    <div className="mt-1 flex items-center gap-2 text-[11px]">
                      <span className={`px-1.5 py-0.5 rounded border ${r.weight === 'high' ? 'text-accent border-accent/30' : 'text-text-muted border-border'}`}>{r.weight}</span>
                      <a href={r.source_url} target="_blank" rel="noreferrer" className="text-blue hover:underline truncate max-w-[240px]">{r.source_url}</a>
                    </div>
                    <div className="mt-0.5 text-[11px] text-text-muted italic">“{r.quote}”</div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="bg-surface border border-border rounded-xl p-5">
            <h2 className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-3">Research · {lead.facts.length} facts, each with its source</h2>
            <ul className="space-y-3">
              {lead.facts.map((f, i) => (
                <li key={i} className="text-sm leading-relaxed">
                  <div className="text-text-dim">{f.fact}</div>
                  <div className="mt-0.5 text-[11px] text-text-muted italic">“{f.quote}”</div>
                  <a href={f.source_url} target="_blank" rel="noreferrer" className="text-[11px] text-blue hover:underline">{f.source_url}</a>
                </li>
              ))}
            </ul>
          </section>

          {(lead.signals || []).length > 0 && (
            <section className="bg-surface border border-border rounded-xl p-5">
              <h2 className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-3">Warm signals · why now</h2>
              <ul className="space-y-3">
                {lead.signals.map((sg, i) => (
                  <li key={i} className="text-sm leading-relaxed">
                    <div className="flex items-center gap-2 mb-0.5">
                      <span className={`text-[9px] uppercase tracking-widest px-1.5 py-0.5 rounded border ${
                        sg.category === 'hiring_finance' ? 'bg-yellow/10 text-yellow border-yellow/30'
                        : sg.category === 'raised_money' ? 'bg-green/10 text-green border-green/30'
                        : sg.category === 'new_channels' ? 'bg-blue/10 text-blue border-blue/30'
                        : 'bg-surface-2 text-text-muted border-border'
                      }`}>{(sg.category || 'other').replace(/_/g, ' ')}</span>
                      <span className="text-text">{sg.signal}</span>
                    </div>
                    {sg.quote && <div className="text-[11px] text-text-muted italic">“{sg.quote}”</div>}
                    {sg.source_url && <a href={sg.source_url} target="_blank" rel="noreferrer" className="text-[11px] text-blue hover:underline">{sg.source_url}</a>}
                  </li>
                ))}
              </ul>
            </section>
          )}

          <section className="bg-surface border border-border rounded-xl p-5">
            <h2 className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-3">Contact</h2>
            <div className="text-sm text-text-dim">
              {lead.contact_name && <div>{lead.contact_name} <span className="text-text-muted">· {lead.contact_title}</span></div>}
              <div className="mt-2 flex gap-2">
                <input
                  className="flex-1 bg-surface-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent transition-colors"
                  placeholder="contact@company.com"
                  value={contactEmail}
                  onChange={(e) => setContactEmail(e.target.value)}
                />
                <button disabled={savingEmail} onClick={saveEmail} className="bg-surface-2 border border-border text-text-dim rounded-lg px-3 text-[12px] hover:text-text disabled:opacity-50">
                  {savingEmail ? '…' : 'Save'}
                </button>
              </div>
            </div>
          </section>
        </div>

        {/* right: the draft */}
        <div className="space-y-6">
          <section className="bg-surface border border-border rounded-xl p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-[10px] text-text-muted uppercase tracking-widest font-medium">First email</h2>
              {!draft && (
                <button
                  disabled={busy || lead.status === 'disqualified'}
                  onClick={() => act(() => api.draftEmail(lead.id).then((r) => setNotice('Draft ready — review below')).then(load), 'Drafted')}
                  className="text-[12px] text-blue hover:underline disabled:opacity-40"
                >
                  {busy ? '…' : 'Generate draft'}
                </button>
              )}
            </div>
            {draft ? (
              <DraftEditor draft={draft} onApprove={approveDraft} onReject={rejectDraft} busy={busy} />
            ) : (
              <p className="text-text-dim text-sm">
                {(lead.drafts || []).length > 0
                  ? 'No pending draft — previous drafts: ' + lead.drafts.map((d) => d.status).join(', ')
                  : 'No draft yet — generate one after the lead is qualified.'}
              </p>
            )}
          </section>
        </div>
      </div>

      <section className="bg-surface border border-border rounded-xl p-5 mt-6">
        <h2 className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-3">
          Journey — how research becomes a booked call
        </h2>
        <ol className="space-y-0">
          {journey.map((stage, i) => (
            <li key={stage.label} className="flex gap-3">
              <div className="flex flex-col items-center">
                <span className={`w-2.5 h-2.5 rounded-full mt-1.5 shrink-0 ${
                  stage.done ? 'bg-green' : 'bg-border'
                }`} />
                {i < journey.length - 1 && <span className="w-px flex-1 bg-border my-0.5" />}
              </div>
              <div className="pb-3">
                <div className={`text-sm ${stage.done ? 'text-text font-medium' : 'text-text-muted'}`}>
                  {stage.label}
                </div>
                <div className="text-[12px] text-text-dim mt-0.5 break-words">{stage.detail}</div>
              </div>
            </li>
          ))}
        </ol>
      </section>

      {(lead.events || []).length > 0 && (
        <section className="bg-surface border border-border rounded-xl p-5 mt-6">
          <h2 className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-3">
            Agent trail — every decision, newest first
          </h2>
          <div className="divide-y divide-border/60">
            {lead.events.map((e) => (
              <div key={e.id} className="py-1.5 flex items-baseline gap-2 text-[12px]">
                <span className="text-text-muted shrink-0 font-mono text-[11px]">{(e.created_at || '').slice(0, 19).replace('T', ' ')}</span>
                <span className={`shrink-0 uppercase tracking-wider text-[9px] px-1.5 py-0.5 rounded border ${TRAIL_STYLE[e.type] || TRAIL_STYLE.research}`}>{e.type}</span>
                <span className="text-text-dim min-w-0">{e.summary}</span>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
