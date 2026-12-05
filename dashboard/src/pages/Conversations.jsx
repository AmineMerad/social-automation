import { useEffect, useState } from 'react';
import { api } from '../api/client';

const CLASSIFICATION_COLORS = {
  booking_intent: 'text-green',
  booking_confirm: 'text-green',
  question: 'text-blue',
  objection: 'text-yellow',
  bot_question: 'text-blue',
  not_interested: 'text-accent',
  other: 'text-text-muted',
};

/** Inbox — every conversation, take over any thread, approve agent replies. */
export default function Conversations() {
  const [threads, setThreads] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [replyBody, setReplyBody] = useState('');
  const [busy, setBusy] = useState(false);
  const [showSimulator, setShowSimulator] = useState(false);
  const [showTrail, setShowTrail] = useState(true);
  const [sim, setSim] = useState({ from_addr: '', subject: '', body: '' });
  const [showBook, setShowBook] = useState(false);
  const [slots, setSlots] = useState(null);

  const openBook = () => {
    const next = !showBook;
    setShowBook(next);
    if (next && !slots) {
      api.slots().then((r) => setSlots(r.data || [])).catch((e) => setError(e.message));
    }
  };

  const bookSlot = async (start) => {
    setBusy(true);
    setError(null);
    try {
      await api.bookCall(detail.id, start);
      setShowBook(false);
      await refresh();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  const loadThreads = (keepSelection = true) => {
    return api.threads()
      .then((r) => {
        setThreads(r.data);
        if (!keepSelection || !selectedId) {
          const firstNeeds = r.data.find((t) => t.needs_human);
          if (firstNeeds) setSelectedId(firstNeeds.id);
          else if (r.data.length) setSelectedId((cur) => cur || r.data[0].id);
        }
      });
  };

  useEffect(() => {
    loadThreads(false).catch((e) => setError(e.message)).finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    api.thread(selectedId).then((r) => setDetail(r.data)).catch((e) => setError(e.message));
  }, [selectedId]);

  const refresh = async () => {
    await loadThreads();
    if (selectedId) setDetail((await api.thread(selectedId)).data);
  };

  const setTakeover = async (val) => {
    setBusy(true);
    try {
      await api.setTakeover(detail.id, val);
      await refresh();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  const approveReply = async (msg, edited) => {
    setBusy(true);
    try {
      await api.approveReply(msg.id, edited ? edited.body : undefined);
      await refresh();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  const discardReply = async (msg) => {
    setBusy(true);
    try {
      await api.discardReply(msg.id);
      await refresh();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  const sendHuman = async () => {
    if (!replyBody.trim()) return;
    setBusy(true);
    try {
      await api.sendHumanMessage(detail.id, replyBody);
      setReplyBody('');
      await refresh();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  const simulate = async () => {
    setBusy(true);
    try {
      await api.simulateInbound(sim.from_addr, sim.subject, sim.body);
      setSim({ from_addr: '', subject: '', body: '' });
      setShowSimulator(false);
      await refresh();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };

  return (
    <div className="flex h-screen">
      {/* thread list */}
      <div className="w-[340px] border-r border-border bg-surface flex flex-col">
        <div className="p-4 border-b border-border flex items-center justify-between">
          <h1 className="text-sm font-semibold tracking-tight">Inbox</h1>
          <button onClick={() => setShowSimulator(!showSimulator)} className="text-[11px] text-text-dim hover:text-text">
            {showSimulator ? 'close' : '+ simulate reply'}
          </button>
        </div>
        {showSimulator && (
          <div className="p-3 border-b border-border space-y-2 bg-surface-2">
            <input className="w-full bg-surface border border-border rounded-lg px-2.5 py-1.5 text-[12px] outline-none focus:border-accent" placeholder="from: jane@company.com"
              value={sim.from_addr} onChange={(e) => setSim({ ...sim, from_addr: e.target.value })} />
            <input className="w-full bg-surface border border-border rounded-lg px-2.5 py-1.5 text-[12px] outline-none focus:border-accent" placeholder="subject"
              value={sim.subject} onChange={(e) => setSim({ ...sim, subject: e.target.value })} />
            <textarea className="w-full bg-surface border border-border rounded-lg px-2.5 py-1.5 text-[12px] outline-none focus:border-accent h-20" placeholder="message body"
              value={sim.body} onChange={(e) => setSim({ ...sim, body: e.target.value })} />
            <button disabled={busy || !sim.from_addr || !sim.body} onClick={simulate}
              className="w-full bg-accent text-white rounded-lg py-1.5 text-[12px] font-medium disabled:opacity-40">
              Run through the agent
            </button>
          </div>
        )}
        <div className="flex-1 overflow-y-auto">
          {loading ? <div className="p-4 text-text-dim text-sm">Loading…</div>
          : threads.length === 0 ? <div className="p-4 text-text-dim text-sm">No conversations yet.</div>
          : threads.map((t) => (
            <button key={t.id} onClick={() => setSelectedId(t.id)}
              className={`w-full text-left px-4 py-3 border-b border-border transition-colors ${
                selectedId === t.id ? 'bg-surface-2' : 'hover:bg-surface-2/60'
              }`}>
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm text-text font-medium truncate">{t.lead_name}</span>
                {t.needs_human && <span className="text-[9px] uppercase tracking-widest bg-accent/10 text-accent border border-accent/30 rounded px-1.5 py-0.5 shrink-0">needs human</span>}
                {t.human_takeover && !t.needs_human && <span className="text-[9px] uppercase tracking-widest bg-blue/10 text-blue border border-blue/30 rounded px-1.5 py-0.5 shrink-0">you</span>}
                {t.status === 'booked' && <span className="text-[9px] uppercase tracking-widest bg-green/10 text-green border border-green/30 rounded px-1.5 py-0.5 shrink-0">booked</span>}
              </div>
              <div className="text-[12px] text-text-dim truncate mt-1">{t.subject || '(no subject)'}</div>
              <div className="text-[11px] text-text-muted mt-0.5 truncate">{t.messages[t.messages.length - 1]?.body?.slice(0, 70)}</div>
            </button>
          ))}
        </div>
      </div>

      {/* conversation view */}
      <div className="flex-1 flex flex-col min-w-0">
        {!detail ? (
          <div className="flex-1 flex items-center justify-center text-text-dim text-sm">Select a conversation</div>
        ) : (
          <>
            <div className="p-4 border-b border-border flex items-center justify-between">
              <div className="min-w-0">
                <div className="text-sm font-semibold truncate">{detail.lead_name} <span className="text-text-muted font-normal">· {detail.lead_domain}</span></div>
                {detail.needs_human && (
                  <div className="text-[12px] text-accent mt-1">⚠ {detail.handoff_reason || 'The agent flagged this thread for you'}</div>
                )}
              </div>
              <div className="shrink-0 flex gap-2">
                <button
                  disabled={busy}
                  onClick={openBook}
                  className={`rounded-lg px-3 py-1.5 text-[12px] font-medium border transition-colors ${
                    showBook
                      ? 'bg-green/10 border-green/30 text-green hover:bg-green/20'
                      : 'bg-surface-2 border-border text-text-dim hover:text-text'
                  }`}
                >
                  Book a call
                </button>
                <button
                  disabled={busy}
                  onClick={() => setTakeover(!detail.human_takeover)}
                  className={`rounded-lg px-3 py-1.5 text-[12px] font-medium border transition-colors ${
                    detail.human_takeover
                      ? 'bg-blue/10 border-blue/30 text-blue hover:bg-blue/20'
                      : 'bg-surface-2 border-border text-text-dim hover:text-text'
                  }`}
                >
                  {detail.human_takeover ? 'You are in control — release' : 'Take over this thread'}
                </button>
              </div>
            </div>

            {error && <div className="mx-4 mt-2 bg-accent/10 border border-accent/30 text-accent text-[12px] rounded-lg px-3 py-2">{error}</div>}

            {showBook && (
              <div className="mx-4 mt-2 border border-green/30 bg-green/5 rounded-lg p-3">
                <div className="text-[11px] uppercase tracking-widest text-text-muted mb-2">
                  Real Cal.com availability — booking {detail.lead_name} into one of these
                </div>
                {slots === null ? (
                  <div className="text-[12px] text-text-dim">Loading slots…</div>
                ) : slots.length === 0 ? (
                  <div className="text-[12px] text-text-dim">No open slots in the next 7 days — free up your Cal.com availability.</div>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    {slots.map((s, i) => (
                      <button key={i} disabled={busy} onClick={() => bookSlot(s.start)}
                        className="bg-surface border border-border rounded-lg px-3 py-1.5 text-[12px] text-text-dim hover:text-text hover:border-green/50 disabled:opacity-40 transition-colors">
                        {new Date(s.start).toLocaleString(undefined, { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            {detail.agent_events?.length > 0 && (
              <div className="mx-4 mt-2 border border-border rounded-lg bg-surface overflow-hidden">
                <button onClick={() => setShowTrail(!showTrail)}
                  className="w-full flex items-center justify-between px-3 py-2 text-[11px] uppercase tracking-widest text-text-muted hover:text-text-dim transition-colors">
                  <span className="inline-flex items-center gap-2">
                    <svg className={`w-3 h-3 transition-transform ${showTrail ? 'rotate-90' : ''}`} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="9 18 15 12 9 6" /></svg>
                    Agent trail — {detail.agent_events.length} decisions
                  </span>
                  <span className="text-[10px] normal-case tracking-normal">{showTrail ? '' : 'show'}</span>
                </button>
                {showTrail && (
                  <div className="max-h-40 overflow-y-auto border-t border-border divide-y divide-border/60">
                    {detail.agent_events.map((e) => (
                      <div key={e.id} className="px-3 py-1.5 flex items-baseline gap-2 text-[11px]">
                        <span className="text-text-muted shrink-0 font-mono">{(e.created_at || '').slice(11, 19)}</span>
                        <span className={`shrink-0 uppercase tracking-wider text-[9px] px-1.5 py-0.5 rounded border ${
                          e.type === 'blocklist' ? 'bg-accent/10 text-accent border-accent/30'
                          : e.type === 'handoff' ? 'bg-yellow/10 text-yellow border-yellow/30'
                          : e.type === 'booking' ? 'bg-green/10 text-green border-green/30'
                          : 'bg-surface-2 text-text-muted border-border'
                        }`}>{e.type}</span>
                        <span className="text-text-dim min-w-0 truncate">{e.summary}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {detail.messages.map((m) => {
                const mine = m.direction === 'out';
                const pending = m.status === 'drafted';
                return (
                  <div key={m.id} className={`flex ${mine ? 'justify-end' : 'justify-start'}`}>
                    <div className={`max-w-[70%] rounded-xl px-4 py-3 border ${
                      pending ? 'border-yellow/40 bg-yellow/5'
                      : mine ? 'bg-surface-2 border-border' : 'bg-surface border-border'
                    }`}>
                      <div className="flex items-center gap-2 mb-1.5 text-[10px] uppercase tracking-widest">
                        <span className={mine ? 'text-blue' : 'text-text-muted'}>{m.sent_by === 'prospect' ? detail.lead_name : m.sent_by}</span>
                        {m.classification && <span className={CLASSIFICATION_COLORS[m.classification] || 'text-text-muted'}>· {m.classification.replace(/_/g, ' ')}{m.confidence ? ` (${Math.round(parseFloat(m.confidence) * 100)}%)` : ''}</span>}
                        {pending && <span className="text-yellow">· awaiting approval</span>}
                      </div>
                      <div className="text-sm text-text whitespace-pre-wrap leading-relaxed">{m.body}</div>
                      {pending && (
                        <div className="flex gap-2 mt-3">
                          <button disabled={busy} onClick={() => approveReply(m)} className="bg-green/10 border border-green/30 text-green rounded-lg px-3 py-1.5 text-[12px] font-medium hover:bg-green/20 disabled:opacity-40">Send it</button>
                          <button disabled={busy} onClick={() => { const v = window.prompt('Edit before sending (leave empty to discard edit)', m.body); if (v && v !== m.body) approveReply(m, { body: v }); }} className="bg-surface-2 border border-border text-text-dim rounded-lg px-3 py-1.5 text-[12px] hover:text-text disabled:opacity-40">Edit &amp; send</button>
                          <button disabled={busy} onClick={() => discardReply(m)} className="bg-accent/10 border border-accent/30 text-accent rounded-lg px-3 py-1.5 text-[12px] hover:bg-accent/20 disabled:opacity-40">Don't send</button>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            {detail.human_takeover ? (
              <div className="p-3 border-t border-border flex gap-2">
                <textarea
                  className="flex-1 bg-surface-2 border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent h-16 resize-none"
                  placeholder="Write as yourself (human reply)…"
                  value={replyBody}
                  onChange={(e) => setReplyBody(e.target.value)}
                />
                <button disabled={busy || !replyBody.trim()} onClick={sendHuman}
                  className="bg-accent text-white rounded-lg px-4 text-sm font-medium hover:bg-accent/90 disabled:opacity-40">Send</button>
              </div>
            ) : (
              <div className="p-3 border-t border-border text-center text-[11px] text-text-muted">
                Agent is handling this thread. Take over to reply yourself.
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
