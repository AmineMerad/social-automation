import { useEffect, useState, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import StatusBadge from '../components/StatusBadge';
import PlatformIcon, { getPlatform } from '../components/PlatformIcon';
import Modal from '../components/Modal';

function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

export default function PostDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [post, setPost] = useState(null);
  const [error, setError] = useState(null);
  const [publishModal, setPublishModal] = useState(false);
  const [selectedPlatforms, setSelectedPlatforms] = useState([]);
  const [scheduleDate, setScheduleDate] = useState('');
  const [acting, setActing] = useState(false);

  const load = useCallback(() => {
    api.post(id).then((r) => setPost(r.data)).catch((e) => setError(e.message));
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const handleGenerate = async () => {
    setActing(true);
    try {
      await api.generateVideo(id);
      load();
    } catch (e) { setError(e.message); }
    setActing(false);
  };

  const handlePublish = async () => {
    if (selectedPlatforms.length === 0) return;
    setActing(true);
    try {
      const body = { platforms: selectedPlatforms };
      if (scheduleDate) body.scheduled_at = new Date(scheduleDate).toISOString();
      await api.publish(id, body);
      setPublishModal(false);
      load();
    } catch (e) { setError(e.message); }
    setActing(false);
  };

  const handleDelete = async () => {
    if (!confirm('Delete this post?')) return;
    try {
      await api.deletePost(id);
      navigate('/posts');
    } catch (e) { setError(e.message); }
  };

  if (error) return <div className="p-8"><div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3">{error}</div></div>;
  if (!post) return <div className="p-8 flex items-center justify-center h-48 text-text-dim"><span className="inline-block w-1.5 h-1.5 rounded-full bg-accent animate-pulse mr-2" /> Loading...</div>;

  return (
    <div className="p-8 max-w-[960px]">
      <button onClick={() => navigate('/posts')} className="text-text-dim text-sm hover:text-text mb-6 flex items-center gap-1.5 transition-colors">&larr; <span>Back to posts</span></button>

      <div className="flex items-start justify-between mb-8">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <span className="font-mono text-text-dim text-xs">#{post.id}</span>
            <StatusBadge status={post.status} />
          </div>
          <h1 className="text-xl font-semibold tracking-tight">{post.topic}</h1>
          <p className="text-text-dim text-sm mt-1">Created {formatDate(post.created_at)}</p>
        </div>
        <div className="flex gap-2">
          {(post.status === 'draft' || post.status === 'video_failed') && (
            <button onClick={handleGenerate} disabled={acting} className="bg-accent text-white text-sm px-5 py-2 rounded-lg hover:bg-accent-dim transition-all disabled:opacity-50 shadow-[0_0_12px_rgba(220,38,38,0.25)]">
              {acting ? 'Generating...' : 'Generate Video'}
            </button>
          )}
          {post.status === 'video_ready' && (
            <button onClick={() => setPublishModal(true)} className="bg-accent text-white text-sm px-5 py-2 rounded-lg hover:bg-accent-dim transition-all shadow-[0_0_12px_rgba(220,38,38,0.25)]">
              Publish
            </button>
          )}
          {post.status !== 'published' && (
            <button onClick={handleDelete} className="border border-accent/30 text-accent text-sm px-4 py-2 rounded-lg hover:bg-accent/10 transition-colors">
              Delete
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6 mb-8">
        <div className="bg-surface border border-border rounded-lg p-5">
          <div className="text-[11px] text-text-dim uppercase tracking-widest font-medium mb-2">Caption</div>
          <p className="text-sm leading-relaxed text-text/80">{post.caption || <span className="text-text-muted italic">No caption</span>}</p>
        </div>

        <div className="space-y-3">
          {post.scheduled_for && (
            <div className="bg-surface border border-border rounded-lg p-5">
              <div className="text-[11px] text-text-dim uppercase tracking-widest font-medium mb-1">Scheduled For</div>
              <div className="text-sm font-mono text-yellow/80">{formatDate(post.scheduled_for)}</div>
            </div>
          )}
          {post.video_url && (
            <div className="bg-surface border border-border rounded-lg p-5">
              <div className="text-[11px] text-text-dim uppercase tracking-widest font-medium mb-1">Video</div>
              <a href={post.video_url} target="_blank" rel="noreferrer" className="text-sm text-accent hover:underline inline-flex items-center gap-1.5">
                <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <polygon points="5 3 19 12 5 21 5 3" />
                </svg>
                Open video &rarr;
              </a>
            </div>
          )}
        </div>
      </div>

      <h2 className="text-sm font-semibold tracking-tight mb-3">Platforms</h2>
      <div className="space-y-1.5">
        {Object.entries(post.platforms || {}).map(([key, p]) => {
          const platform = getPlatform(key);
          return (
            <div key={key} className="flex items-center gap-4 bg-surface border border-border rounded-lg px-5 py-3.5">
              <span className="w-8 h-8 bg-bg border border-border rounded-lg flex items-center justify-center shrink-0">
                <PlatformIcon id={key} size="sm" />
              </span>
              <span className="text-sm font-medium w-24 shrink-0">{platform.label}</span>
              <StatusBadge status={p.status} />
              <span className="flex-1 text-xs text-text-dim truncate ml-2">{p.text || ''}</span>
              <div className="flex items-center gap-2 shrink-0">
                {p.post_url && (
                  <a href={p.post_url} target="_blank" rel="noreferrer" className="text-accent text-xs hover:underline inline-flex items-center gap-1">
                    Open <svg className="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" /><polyline points="15 3 21 3 21 9" /><line x1="10" y1="14" x2="21" y2="3" /></svg>
                  </a>
                )}
                {p.error && (
                  <span className="text-accent text-xs" title={p.error}>
                    <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><line x1="12" y1="8" x2="12" y2="12" /><line x1="12" y1="16" x2="12.01" y2="16" /></svg>
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <Modal open={publishModal} onClose={() => setPublishModal(false)} title="Publish Post">
        <div className="space-y-5">
          <div>
            <div className="text-xs text-text-dim mb-3 uppercase tracking-wider font-medium">Platforms</div>
            <div className="space-y-2">
              {['x', 'linkedin', 'instagram', 'tiktok'].map((p) => {
                const platform = getPlatform(p);
                return (
                  <label key={p} className="flex items-center gap-3 px-3 py-2.5 bg-bg border border-border rounded-lg cursor-pointer hover:border-accent/30 transition-colors">
                    <input
                      type="checkbox"
                      checked={selectedPlatforms.includes(p)}
                      onChange={(e) => {
                        if (e.target.checked) setSelectedPlatforms([...selectedPlatforms, p]);
                        else setSelectedPlatforms(selectedPlatforms.filter((x) => x !== p));
                      }}
                      className="accent-accent w-4 h-4"
                    />
                    <PlatformIcon id={p} size="sm" />
                    <span className="text-sm">{platform.label}</span>
                  </label>
                );
              })}
            </div>
          </div>
          <div>
            <div className="text-xs text-text-dim mb-2 uppercase tracking-wider font-medium">Schedule <span className="text-text-muted normal-case">(optional)</span></div>
            <input
              type="datetime-local"
              value={scheduleDate}
              onChange={(e) => setScheduleDate(e.target.value)}
              className="w-full bg-bg border border-border rounded-lg px-3 py-2.5 text-sm text-text outline-none focus:border-accent transition-colors"
            />
          </div>
          <div className="flex gap-2 pt-1">
            <button onClick={handlePublish} disabled={selectedPlatforms.length === 0 || acting} className="flex-1 bg-accent text-white text-sm py-2.5 rounded-lg hover:bg-accent-dim transition-all disabled:opacity-50 font-medium">
              {acting ? 'Publishing...' : scheduleDate ? 'Schedule' : 'Publish Now'}
            </button>
            <button onClick={() => setPublishModal(false)} className="px-5 text-sm text-text-dim hover:text-text transition-colors">Cancel</button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
