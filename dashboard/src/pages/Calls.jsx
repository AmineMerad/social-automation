import { useEffect, useState } from 'react';

/** Booked calls + the real slots the agent can offer. */
export default function Calls() {
  const [calls, setCalls] = useState([]);
  const [slots, setSlots] = useState(null);
  const [slotsError, setSlotsError] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      fetch('/api/calls').then((r) => r.json()),
      fetch('/api/calls/slots').then((r) => r.json()).catch(() => null),
    ])
      .then(([callsRes, slotsRes]) => {
        setCalls(callsRes.data || []);
        if (slotsRes && !slotsRes.detail) setSlots(slotsRes);
        else setSlotsError('Calendar not connected');
      })
      .catch(() => setSlotsError('Could not load calls'))
      .finally(() => setLoading(false));
  }, []);

  const fmt = (iso) => {
    try {
      return new Date(iso).toLocaleString(undefined, {
        weekday: 'short', month: 'short', day: 'numeric',
        hour: 'numeric', minute: '2-digit',
      });
    } catch { return iso; }
  };

  return (
    <div className="p-8 max-w-[1100px]">
      <div className="mb-6">
        <h1 className="text-xl font-semibold tracking-tight">Calls</h1>
        <p className="text-text-dim text-sm mt-1">Calls the agent booked, straight from Cal.com.</p>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-48 text-text-dim text-sm">
          <span className="inline-block w-1.5 h-1.5 rounded-full bg-accent animate-pulse mr-2" /> Loading...
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-[1.4fr_1fr] gap-6">
          <div className="bg-surface border border-border rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-border text-[10px] text-text-muted uppercase tracking-widest font-medium">
              Booked ({calls.filter((c) => c.status === 'booked').length})
            </div>
            {calls.length === 0 ? (
              <div className="text-center py-16 text-text-dim text-sm">
                No calls yet. When a prospect picks a slot, it shows up here.
              </div>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-[10px] text-text-muted uppercase tracking-widest border-b border-border">
                    <th className="px-4 py-2.5 font-medium">Company</th>
                    <th className="px-4 py-2.5 font-medium">When</th>
                    <th className="px-4 py-2.5 font-medium">Attendee</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {calls.map((c) => (
                    <tr key={c.id} className="border-b border-border last:border-0">
                      <td className="px-4 py-3 text-text">{c.lead_name}</td>
                      <td className="px-4 py-3 text-text-dim">{fmt(c.start_time)} <span className="text-text-muted text-[11px]">({c.timezone})</span></td>
                      <td className="px-4 py-3 text-text-dim text-[12px]">{c.attendee_email}</td>
                      <td className="px-4 py-3">
                        <span className={`text-[11px] border rounded px-1.5 py-0.5 ${c.status === 'booked' ? 'text-green border-green/30 bg-green/5' : 'text-text-muted border-border bg-surface-2'}`}>
                          {c.status}
                        </span>
                        {c.calcom_url && (
                          <a href={c.calcom_url} target="_blank" rel="noreferrer" className="text-[11px] text-blue hover:underline ml-2">booking</a>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>

          <div className="bg-surface border border-border rounded-xl p-5">
            <div className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-3">Open slots (Cal.com)</div>
            {slotsError ? (
              <div className="text-text-dim text-sm">
                {slotsError}. Connect your calendar in{' '}
                <a href="/settings" className="text-accent hover:underline">Settings → Calendar (Cal.com)</a>{' '}
                — the agent offers these real times to prospects who want a call.
              </div>
            ) : (
              <ul className="space-y-2">
                {(slots?.data || []).map((s, i) => (
                  <li key={i} className="flex items-center gap-2 text-sm text-text-dim">
                    <span className="w-1.5 h-1.5 rounded-full bg-green" />
                    {fmt(s.start)}
                  </li>
                ))}
                {(slots?.data || []).length === 0 && <li className="text-text-dim text-sm">No open slots in the next 7 days.</li>}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
