import { useEffect, useState } from 'react';
import { api } from '../api/client';

const PLATFORM_ICONS = { x: '✕', linkedin: 'in', instagram: '◻', tiktok: '♪', facebook: 'ƒ', reddit: '◉' };

export default function Platforms() {
  const [platforms, setPlatforms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.platforms()
      .then((r) => setPlatforms(r.data))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="p-8 max-w-[640px]">
      <div className="mb-8">
        <h1 className="text-xl font-semibold">Platforms</h1>
        <p className="text-text-dim text-sm mt-1">Connected accounts status</p>
      </div>

      {error && (
        <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-6">{error}</div>
      )}

      {loading ? (
        <div className="flex items-center justify-center h-48 text-text-dim">
          <span className="inline-block w-2 h-2 rounded-full bg-accent animate-pulse mr-2" /> Loading...
        </div>
      ) : (
        <div className="space-y-2">
          {platforms.map((p) => (
            <div key={p.id} className="flex items-center gap-4 bg-surface border border-border rounded-lg px-5 py-4">
              <span className="w-8 h-8 bg-surface-2 border border-border rounded flex items-center justify-center text-xs font-mono">
                {PLATFORM_ICONS[p.id] || p.id[0].toUpperCase()}
              </span>
              <div className="flex-1">
                <div className="text-sm font-medium">{p.name}</div>
                {p.username && <div className="text-xs text-text-dim">{p.username}</div>}
              </div>
              <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-medium tracking-wider uppercase rounded ${
                p.connected
                  ? 'border border-green/30 text-green'
                  : 'border border-border text-text-muted'
              }`}>
                <span className={`w-1.5 h-1.5 rounded-full ${p.connected ? 'bg-green' : 'bg-text-muted'}`} />
                {p.connected ? 'Connected' : 'Disconnected'}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
