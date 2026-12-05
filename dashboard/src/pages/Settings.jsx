import { useEffect, useState } from 'react';
import { api } from '../api/client';

// Resend's domain-verification page — users add their sending domain here first
const RESEND_DOMAINS_URL = 'https://resend.com/domains';

function CalendarCard() {
  const [cal, setCal] = useState(null);
  const [apiKey, setApiKey] = useState('');
  const [replaceKey, setReplaceKey] = useState(false);
  const [eventTypeId, setEventTypeId] = useState('');
  const [eventTypes, setEventTypes] = useState(null);
  const [typesError, setTypesError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const load = () => {
    api.calendarSettings()
      .then((r) => {
        setCal(r.data);
        setEventTypeId(r.data.calcom_event_type_id ? String(r.data.calcom_event_type_id) : '');
      })
      .catch((e) => setError(e.message));
  };
  useEffect(load, []);

  const loadEventTypes = () => {
    setTypesError(null);
    api.calendarEventTypes()
      .then((r) => setEventTypes(r.data))
      .catch((e) => setTypesError(e.message));
  };

  const save = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const body = {};
      if (apiKey.trim()) body.calcom_api_key = apiKey.trim();
      if (eventTypeId.trim()) body.calcom_event_type_id = parseInt(eventTypeId, 10);
      const r = await api.saveCalendarSettings(body);
      setCal(r.data);
      setEventTypeId(r.data.calcom_event_type_id ? String(r.data.calcom_event_type_id) : '');
      setApiKey('');
      setReplaceKey(false);
      setNotice(r.data.configured
        ? 'Saved — the agent can now offer real Cal.com slots.'
        : 'Saved — both the API key and an event type id are needed before slots appear.');
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const keySet = cal?.calcom_api_key_set;

  return (
    <div className="bg-surface border border-border rounded-xl p-5 mb-6">
      <div className="flex items-center justify-between mb-1">
        <h2 className="text-text font-medium">Calendar (Cal.com)</h2>
        <span className={`text-[12px] px-2 py-0.5 rounded-full border ${
          cal?.configured
            ? 'text-green border-green/30 bg-green/10'
            : 'text-accent border-accent/30 bg-accent/10'
        }`}>
          {cal === null ? '…' : cal.configured ? 'Connected' : 'Not connected'}
        </span>
      </div>
      <p className="text-text-dim text-sm mb-4">
        When connected, the agent offers your real available times to prospects who want a call,
        and books them directly.
      </p>

      {notice && <div className="bg-green/10 border border-green/30 text-green text-sm rounded-lg px-4 py-3 mb-4">{notice}</div>}
      {error && <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-4">{error}</div>}

      <div className="space-y-4">
        <div>
          <label className="block text-[12px] text-text-muted uppercase tracking-widest font-medium mb-1.5">Cal.com API key</label>
          {keySet && !replaceKey ? (
            <div className="flex items-center gap-3">
              <span className="text-green text-sm">✓ API key set</span>
              <button onClick={() => setReplaceKey(true)} className="text-[12px] text-text-muted hover:text-text-dim underline">Replace</button>
            </div>
          ) : (
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="cal_live_..."
              className="w-full bg-surface-2 border border-border rounded-lg px-3 py-2 text-sm text-text outline-none focus:border-accent transition-colors font-mono"
            />
          )}
          <p className="text-text-muted text-[12px] mt-1.5">
            Generate one at{' '}
            <a href="https://cal.com/settings/developer" target="_blank" rel="noreferrer" className="text-accent hover:underline">cal.com → Settings → Developer → API Keys</a>.
            The key starts with <span className="font-mono">cal_live_</span>.
          </p>
        </div>

        <div>
          <label className="block text-[12px] text-text-muted uppercase tracking-widest font-medium mb-1.5">Event type id</label>
          <div className="flex gap-2 items-center">
            <input
              type="number"
              value={eventTypeId}
              onChange={(e) => setEventTypeId(e.target.value)}
              placeholder="e.g. 123456"
              className="w-40 bg-surface-2 border border-border rounded-lg px-3 py-2 text-sm text-text outline-none focus:border-accent transition-colors"
            />
            <button
              onClick={loadEventTypes}
              disabled={!keySet}
              className="text-[12px] text-text-muted hover:text-text border border-border rounded-lg px-3 py-2 hover:border-text-muted transition-colors disabled:opacity-40"
            >
              Fetch my event types
            </button>
          </div>
          {eventTypes !== null && eventTypes.length === 0 && (
            <p className="text-text-muted text-[12px] mt-1.5">No event types yet — create one at <a href="https://app.cal.com/event-types" target="_blank" rel="noreferrer" className="text-accent hover:underline">app.cal.com/event-types</a>.</p>
          )}
          {eventTypes !== null && eventTypes.length > 0 && (
            <div className="mt-2 space-y-1">
              {eventTypes.map((ev) => (
                <button
                  key={ev.id}
                  onClick={() => setEventTypeId(String(ev.id))}
                  className={`block w-full text-left text-sm px-3 py-2 rounded-lg border transition-colors ${
                    eventTypeId === String(ev.id)
                      ? 'border-accent/50 bg-accent/10 text-accent'
                      : 'border-border text-text-dim hover:text-text hover:border-text-muted'
                  }`}
                >
                  <span className="font-mono text-[12px] mr-2">id={ev.id}</span>
                  {ev.title} {ev.length ? `(${ev.length} min)` : ''}
                </button>
              ))}
            </div>
          )}
          {typesError && <p className="text-accent text-[12px] mt-1.5">{typesError}</p>}
          <p className="text-text-muted text-[12px] mt-1.5">
            The meeting type prospects book (e.g. "Intro call, 30m"). Create one at{' '}
            <a href="https://app.cal.com/event-types" target="_blank" rel="noreferrer" className="text-accent hover:underline">app.cal.com/event-types</a>{' '}
            if you haven't, then fetch and click it.
          </p>
        </div>

        <button
          onClick={save}
          disabled={busy || !cal}
          className="bg-accent text-white rounded-lg px-4 py-2 text-sm font-medium hover:bg-accent/90 transition-colors disabled:opacity-50"
        >
          {busy ? 'Saving…' : 'Save calendar settings'}
        </button>
      </div>
    </div>
  );
}

export default function Settings() {
  const [email, setEmail] = useState(null);
  const [apiKey, setApiKey] = useState('');
  const [replaceKey, setReplaceKey] = useState(false);
  const [fromAddr, setFromAddr] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);

  const load = () => {
    api.emailSettings()
      .then((r) => {
        setEmail(r.data);
        setFromAddr(r.data.resend_from || '');
      })
      .catch((e) => setError(e.message));
  };
  useEffect(load, []);

  const save = async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const body = { resend_from: fromAddr };
      if (apiKey.trim()) body.resend_api_key = apiKey.trim();
      const r = await api.saveEmailSettings(body);
      setEmail(r.data);
      setFromAddr(r.data.resend_from || '');
      setApiKey('');
      setReplaceKey(false);
      setNotice(r.data.configured
        ? 'Saved — email sending is ready.'
        : 'Saved — add the other half of the config (API key and From address) to start sending.');
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const keySet = email?.resend_api_key_set;

  return (
    <div className="p-8 max-w-[720px]">
      <div className="mb-6">
        <h1 className="text-xl font-semibold tracking-tight">Settings</h1>
        <p className="text-text-dim text-sm mt-1">Platform configuration, editable here — no restart needed.</p>
      </div>

      <div className="bg-surface border border-border rounded-xl p-5 mb-6">
        <div className="flex items-center justify-between mb-1">
          <h2 className="text-text font-medium">Email configuration</h2>
          <span className={`text-[12px] px-2 py-0.5 rounded-full border ${
            email?.configured
              ? 'text-green border-green/30 bg-green/10'
              : 'text-accent border-accent/30 bg-accent/10'
          }`}>
            {email === null ? '…' : email.configured ? 'Ready to send' : 'Not configured'}
          </span>
        </div>
        <p className="text-text-dim text-sm mb-4">
          Outbound emails (approved drafts and agent replies) are sent through{' '}
          <a href="https://resend.com" target="_blank" rel="noreferrer" className="text-accent hover:underline">Resend</a>.
        </p>

        {notice && <div className="bg-green/10 border border-green/30 text-green text-sm rounded-lg px-4 py-3 mb-4">{notice}</div>}
        {error && <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-4">{error}</div>}

        <div className="space-y-4">
          <div>
            <label className="block text-[12px] text-text-muted uppercase tracking-widest font-medium mb-1.5">Resend API key</label>
            {keySet && !replaceKey ? (
              <div className="flex items-center gap-3">
                <span className="text-green text-sm">✓ API key set</span>
                <button onClick={() => setReplaceKey(true)} className="text-[12px] text-text-muted hover:text-text-dim underline">Replace</button>
              </div>
            ) : (
              <input
                type="password"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder="re_..."
                className="w-full bg-surface-2 border border-border rounded-lg px-3 py-2 text-sm text-text outline-none focus:border-accent transition-colors font-mono"
              />
            )}
            <p className="text-text-muted text-[12px] mt-1.5">Create one in Resend → API Keys.</p>
          </div>

          <div>
            <label className="block text-[12px] text-text-muted uppercase tracking-widest font-medium mb-1.5">From address (RESEND_FROM)</label>
            <input
              type="text"
              value={fromAddr}
              onChange={(e) => setFromAddr(e.target.value)}
              placeholder='Ledgerwise <you@yourdomain.com>'
              className="w-full bg-surface-2 border border-border rounded-lg px-3 py-2 text-sm text-text outline-none focus:border-accent transition-colors"
            />
            <p className="text-text-muted text-[12px] mt-1.5">
              Format: <span className="font-mono">Your Name &lt;you@yourdomain.com&gt;</span> or just the email address.
            </p>
          </div>

          <div className="bg-surface-2 border border-border rounded-lg px-4 py-3 text-sm">
            <p className="text-text-dim">
              Before the From address will work, your sending domain must be verified by Resend.
              Add your domain in{' '}
              <a href={RESEND_DOMAINS_URL} target="_blank" rel="noreferrer" className="text-accent hover:underline">
                Resend → Domains
              </a>{' '}
              and add the DNS records Resend shows you (SPF, DKIM). Once the domain shows{' '}
              <span className="text-green">Verified</span>, any address on it can send.
            </p>
          </div>

          <button
            onClick={save}
            disabled={busy || !email}
            className="bg-accent text-white rounded-lg px-4 py-2 text-sm font-medium hover:bg-accent/90 transition-colors disabled:opacity-50"
          >
            {busy ? 'Saving…' : 'Save email settings'}
          </button>
        </div>
      </div>

      <CalendarCard />
    </div>
  );
}
