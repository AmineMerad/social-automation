import { useEffect, useState, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import StatusBadge from '../components/StatusBadge';
import Modal from '../components/Modal';

function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

const PLATFORM_NAMES = { x: 'X / Twitter', linkedin: 'LinkedIn', instagram: 'Instagram', tiktok: 'TikTok' };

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
  if (!post) return <div className="p-8 flex items-center justify-center h-48 text-text-dim"><span className="inline-block w-2 h-2 rounded-full bg-accent animate-pulse mr-2" /> Loading...</div>;

  return (
    <div className="p-8 max-w-[960px]">
      <button onClick={() => navigate('/posts')} className="text-text-dim text-sm hover:text-text mb-6 flex items-center gap-1.5">&larr; Back to posts</button>

      <div className="flex items-start justify-between mb-8">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <span className="font-mono text-text-dim text-xs">#{post.id}</span>
            <StatusBadge status={post.status} />
          </div>
          <h1 className="text-xl font-semibold">{post.topic}</h1>
          <p className="text-text-dim text-sm mt-1">Created {formatDate(post.created_at)}</p>
        </div>
        <div className="flex gap-2">
          {(post.status === 'draft' || post.status === 'video_failed') && (
            <button onClick={handleGenerate} disabled={acting} className="bg-accent text-white text-sm px-4 py-2 rounded hover:bg-accent-dim transition-colors disabled:opacity-50">
              {acting ? 'Generating...' : 'Generate Video'}
            </button>
          )}
          {post.status === 'video_ready' && (
            <button onClick={() => setPublishModal(true)} className="bg-accent text-white text-sm px-4 py-2 rounded hover:bg-accent-dim transition-colors">
              Publish
            </button>
          )}
          {post.status !== 'published' && (
            <button onClick={handleDelete} className="border border-accent/30 text-accent text-sm px-4 py-2 rounded hover:bg-accent/10 transition-colors">
              Delete
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6 mb-8">
        <div className="bg-surface border border-border rounded-lg p-4">
          <div className="text-[11px] text-text-dim uppercase tracking-widest font-medium mb-2">Caption</div>
          <p className="text-sm leading-relaxed">{post.caption || 'No caption'}</p>
        </div>

        <div className="space-y-3">
          {post.scheduled_for && (
            <div className="bg-surface border border-border rounded-lg p-4">
              <div className="text-[11px] text-text-dim uppercase tracking-widest font-medium mb-1">Scheduled For</div>
              <div className="text-sm font-mono">{formatDate(post.scheduled_for)}</div>
            </div>
          )}
          {post.video_url && (
            <div className="bg-surface border border-border rounded-lg p-4">
              <div className="text-[11px] text-text-dim uppercase tracking-widest font-medium mb-1">Video</div>
              <a href={post.video_url} target="_blank" rel="noreferrer" className="text-sm text-accent hover:underline">Open video &rarr;</a>
            </div>
          )}
        </div>
      </div>

      <h2 className="text-sm font-semibold mb-3">Platforms</h2>
      <div className="space-y-2">
        {Object.entries(post.platforms || {}).map(([key, p]) => (
          <div key={key} className="flex items-center gap-4 bg-surface border border-border rounded-lg px-5 py-3">
            <span className="w-20 text-sm font-medium">{PLATFORM_NAMES[key] || key}</span>
            <StatusBadge status={p.status} />
            <span className="flex-1 text-xs text-text-dim truncate">{p.text || ''}</span>
            {p.post_url && (
              <a href={p.post_url} target="_blank" rel="noreferrer" className="text-accent text-xs hover:underline shrink-0">Open</a>
            )}
            {p.error && <span className="text-accent text-xs shrink-0" title={p.error}>⚠</span>}
          </div>
        ))}
      </div>

      <Modal open={publishModal} onClose={() => setPublishModal(false)} title="Publish Post">
        <div className="space-y-4">
          <div>
            <div className="text-xs text-text-dim mb-2 uppercase tracking-wider font-medium">Platforms</div>
            {['x', 'linkedin', 'instagram', 'tiktok'].map((p) => (
              <label key={p} className="flex items-center gap-3 py-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={selectedPlatforms.includes(p)}
                  onChange={(e) => {
                    if (e.target.checked) setSelectedPlatforms([...selectedPlatforms, p]);
                    else setSelectedPlatforms(selectedPlatforms.filter((x) => x !== p));
                  }}
                  className="accent-accent"
                />
                <span className="text-sm">{PLATFORM_NAMES[p]}</span>
              </label>
            ))}
          </div>
          <div>
            <div className="text-xs text-text-dim mb-1 uppercase tracking-wider font-medium">Schedule (optional)</div>
            <input
              type="datetime-local"
              value={scheduleDate}
              onChange={(e) => setScheduleDate(e.target.value)}
              className="w-full bg-bg border border-border rounded px-3 py-2 text-sm text-text outline-none focus:border-accent"
            />
          </div>
          <div className="flex gap-2 pt-2">
            <button onClick={handlePublish} disabled={selectedPlatforms.length === 0 || acting} className="flex-1 bg-accent text-white text-sm py-2 rounded hover:bg-accent-dim transition-colors disabled:opacity-50">
              {acting ? 'Publishing...' : scheduleDate ? 'Schedule' : 'Publish Now'}
            </button>
            <button onClick={() => setPublishModal(false)} className="px-4 text-sm text-text-dim hover:text-text">Cancel</button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
