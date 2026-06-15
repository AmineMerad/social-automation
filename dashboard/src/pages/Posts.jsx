import { useEffect, useState } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { api } from '../api/client';
import StatusBadge from '../components/StatusBadge';
import PlatformIcon from '../components/PlatformIcon';

const STATUS_FILTERS = ['', 'draft', 'video_ready', 'video_failed', 'scheduled', 'publishing', 'published', 'failed'];
const PLATFORMS = ['x', 'linkedin', 'instagram', 'tiktok'];

export default function Posts() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [posts, setPosts] = useState([]);
  const [meta, setMeta] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const status = searchParams.get('status') || '';
  const page = parseInt(searchParams.get('page') || '1', 10);
  const q = searchParams.get('q') || '';

  useEffect(() => {
    setLoading(true);
    api.posts({ status: status || undefined, page, q: q || undefined })
      .then((r) => { setPosts(r.data); setMeta(r.meta); })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [status, page, q]);

  const setFilter = (key, val) => {
    const next = new URLSearchParams(searchParams);
    if (val) next.set(key, val); else next.delete(key);
    if (key !== 'page') next.delete('page');
    setSearchParams(next);
  };

  return (
    <div className="p-8 max-w-[1400px]">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Posts</h1>
          {meta && <p className="text-text-dim text-sm mt-1">{meta.total} posts</p>}
        </div>
        <div className="flex items-center gap-3">
          <div className="relative">
            <svg className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-text-muted" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="11" cy="11" r="8" /><path d="m21 21-4.35-4.35" />
            </svg>
            <input
              className="bg-surface border border-border rounded-lg pl-9 pr-3 py-2 text-sm w-52 text-text placeholder-text-muted outline-none focus:border-accent transition-colors"
              placeholder="Search topics..."
              value={q}
              onChange={(e) => setFilter('q', e.target.value)}
            />
          </div>
        </div>
      </div>

      <div className="flex gap-1.5 mb-6 flex-wrap">
        {STATUS_FILTERS.map((s) => (
          <button
            key={s}
            onClick={() => setFilter('status', s)}
            className={`px-3 py-1.5 rounded-lg text-[11px] font-medium tracking-wider uppercase transition-all ${
              status === s
                ? 'bg-accent text-white shadow-[0_0_12px_rgba(220,38,38,0.3)]'
                : 'bg-surface border border-border text-text-dim hover:text-text hover:border-text-muted'
            }`}
          >
            {s || 'All'}
          </button>
        ))}
      </div>

      {error && (
        <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-6">{error}</div>
      )}

      {loading ? (
        <div className="flex items-center justify-center h-48 text-text-dim text-sm">
          <span className="inline-block w-1.5 h-1.5 rounded-full bg-accent animate-pulse mr-2" /> Loading...
        </div>
      ) : posts.length === 0 ? (
        <div className="text-text-dim text-sm text-center py-16 border border-dashed border-border rounded-lg">No posts found</div>
      ) : (
        <div className="space-y-1.5">
          {posts.map((post) => (
            <Link
              key={post.id}
              to={`/posts/${post.id}`}
              className="flex items-center gap-4 bg-surface border border-border rounded-lg px-5 py-4 hover:bg-surface-2 hover:border-accent/20 transition-all group"
            >
              <span className="font-mono text-text-dim text-xs w-8 shrink-0">#{post.id}</span>
              <div className="flex-1 min-w-0">
                <div className="text-sm font-medium truncate group-hover:text-text transition-colors">{post.topic}</div>
                <div className="flex items-center gap-2 mt-0.5">
                  <span className="text-[11px] text-text-dim">
                    {new Date(post.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
                  </span>
                  {post.scheduled_for && (
                    <>
                      <span className="text-text-muted text-[10px]">·</span>
                      <span className="text-[11px] text-yellow/70">
                        {new Date(post.scheduled_for).toLocaleDateString('en-US', { month: 'short', day: 'numeric', hour: '2-digit' })}
                      </span>
                    </>
                  )}
                </div>
              </div>
              <div className="flex items-center gap-2">
                {PLATFORMS.map((p) => {
                  const ps = post.platforms?.[p];
                  if (!ps) return null;
                  const dot = ps.status === 'published' ? 'text-green' : ps.status === 'failed' ? 'text-accent' : ps.status === 'publishing' ? 'text-blue' : 'text-text-muted';
                  return (
                    <span key={p} className="relative flex items-center justify-center" title={`${p}: ${ps.status}`}>
                      <PlatformIcon id={p} size="sm" />
                      <span className={`absolute -top-0.5 -right-0.5 w-1.5 h-1.5 rounded-full ${dot} ${ps.status === 'publishing' ? 'animate-pulse' : ''}`} style={{ filter: 'drop-shadow(0 0 2px currentColor)' }} />
                    </span>
                  );
                })}
              </div>
              <StatusBadge status={post.status} />
            </Link>
          ))}
        </div>
      )}

      {meta && meta.total_pages > 1 && (
        <div className="flex items-center justify-center gap-2 mt-8">
          <button
            disabled={page <= 1}
            onClick={() => setFilter('page', String(page - 1))}
            className="px-3 py-1.5 text-xs bg-surface border border-border rounded-lg disabled:opacity-30 hover:bg-surface-2 transition-colors"
          >
            Prev
          </button>
          <span className="text-xs text-text-dim font-mono px-3">{page} / {meta.total_pages}</span>
          <button
            disabled={page >= meta.total_pages}
            onClick={() => setFilter('page', String(page + 1))}
            className="px-3 py-1.5 text-xs bg-surface border border-border rounded-lg disabled:opacity-30 hover:bg-surface-2 transition-colors"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}
