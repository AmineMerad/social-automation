import { useEffect, useState } from 'react';
import { api } from '../api/client';
import PlatformIcon from '../components/PlatformIcon';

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
        <h1 className="text-xl font-semibold tracking-tight">Platforms</h1>
        <p className="text-text-dim text-sm mt-1">Connected accounts status</p>
      </div>

      {error && (
        <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-6">{error}</div>
      )}

      {loading ? (
        <div className="flex items-center justify-center h-48 text-text-dim text-sm">
          <span className="inline-block w-1.5 h-1.5 rounded-full bg-accent animate-pulse mr-2" /> Loading...
        </div>
      ) : (
        <div className="space-y-1.5">
          {platforms.map((p) => (
            <div key={p.id} className="flex items-center gap-4 bg-surface border border-border rounded-lg px-5 py-4 hover:bg-surface-2 transition-colors group">
              <span className="w-9 h-9 bg-bg border border-border rounded-lg flex items-center justify-center group-hover:border-accent/30 transition-colors">
                <PlatformIcon id={p.id} size="md" />
              </span>
              <div className="flex-1 min-w-0">
                <div className="text-sm font-medium">{p.name}</div>
                {p.username && <div className="text-xs text-text-dim mt-0.5 font-mono">{p.username}</div>}
              </div>
              <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-medium tracking-wider uppercase rounded-full ${
                p.connected
                  ? 'bg-green/10 text-green border border-green/20'
                  : 'bg-surface-2 text-text-muted border border-border'
              }`}>
                <span className={`w-1.5 h-1.5 rounded-full ${p.connected ? 'bg-green shadow-[0_0_4px_rgba(34,197,94,0.5)]' : 'bg-text-muted'}`} />
                {p.connected ? 'Connected' : 'Disconnected'}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
