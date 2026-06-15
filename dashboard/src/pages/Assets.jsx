import { useEffect, useState } from 'react';
import { api } from '../api/client';

export default function Assets() {
  const [assets, setAssets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.assets()
      .then((r) => setAssets(r.data))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="p-8 max-w-[1280px]">
      <div className="mb-8">
        <h1 className="text-xl font-semibold">Brand Assets</h1>
        <p className="text-text-dim text-sm mt-1">Ingested brand bucket images</p>
      </div>

      {error && (
        <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-6">{error}</div>
      )}

      {loading ? (
        <div className="flex items-center justify-center h-48 text-text-dim">
          <span className="inline-block w-2 h-2 rounded-full bg-accent animate-pulse mr-2" /> Loading...
        </div>
      ) : assets.length === 0 ? (
        <div className="text-text-dim text-sm text-center py-16 border border-dashed border-border rounded-lg">No assets yet</div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
          {assets.map((asset) => (
            <div key={asset.id} className="bg-surface border border-border rounded-lg overflow-hidden hover:border-accent/30 transition-colors">
              {asset.url && (
                <div className="aspect-[4/3] bg-surface-2 overflow-hidden">
                  <img src={asset.url} alt={asset.description || asset.filename} className="w-full h-full object-cover" loading="lazy" />
                </div>
              )}
              <div className="p-3">
                <div className="text-xs font-medium truncate">{asset.filename}</div>
                {asset.description && <p className="text-[10px] text-text-dim mt-0.5 line-clamp-2">{asset.description}</p>}
                {asset.tags && (
                  <div className="flex gap-1 mt-2 flex-wrap">
                    {asset.tags.split(',').map((tag) => (
                      <span key={tag.trim()} className="text-[9px] bg-surface-2 text-text-muted px-1.5 py-0.5 rounded">{tag.trim()}</span>
                    ))}
                  </div>
                )}
                {asset.colors && (
                  <div className="flex gap-1 mt-2">
                    {asset.colors.split(',').map((c) => (
                      <span key={c.trim()} className="w-4 h-4 rounded-full border border-border" style={{ background: c.trim() }} title={c.trim()} />
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
