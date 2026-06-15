import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import StatusBadge from '../components/StatusBadge';

export default function PlanDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [plan, setPlan] = useState(null);
  const [error, setError] = useState(null);
  const [acting, setActing] = useState(false);
  const [note, setNote] = useState({});

  useEffect(() => {
    api.plan(id).then((r) => setPlan(r.data)).catch((e) => setError(e.message));
  }, [id]);

  const handleVote = async (ideaId, decision) => {
    setActing(true);
    try {
      await api.vote(ideaId, { decision, note: note[ideaId] || undefined });
      const r = await api.plan(id);
      setPlan(r.data);
    } catch (e) { setError(e.message); }
    setActing(false);
  };

  const handlePropose = async () => {
    setActing(true);
    try {
      await api.proposeIdeas(id);
      const r = await api.plan(id);
      setPlan(r.data);
    } catch (e) { setError(e.message); }
    setActing(false);
  };

  const handleFinalize = async () => {
    setActing(true);
    try {
      await api.finalizePlan(id);
      const r = await api.plan(id);
      setPlan(r.data);
    } catch (e) { setError(e.message); }
    setActing(false);
  };

  const handleGenerate = async () => {
    setActing(true);
    try {
      await api.generatePosts(id);
    } catch (e) { setError(e.message); }
    setActing(false);
  };

  if (error) return <div className="p-8"><div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3">{error}</div></div>;
  if (!plan) return <div className="p-8 flex items-center justify-center h-48 text-text-dim"><span className="inline-block w-2 h-2 rounded-full bg-accent animate-pulse mr-2" /> Loading...</div>;

  const approved = plan.ideas?.filter((i) => i.status === 'approved').length || 0;

  return (
    <div className="p-8 max-w-[960px]">
      <button onClick={() => navigate('/plans')} className="text-text-dim text-sm hover:text-text mb-6 flex items-center gap-1.5">&larr; Back to plans</button>

      <div className="flex items-start justify-between mb-8">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h1 className="text-xl font-semibold">Plan {plan.month}/{plan.year}</h1>
            <StatusBadge status={plan.status} />
          </div>
          <p className="text-text-dim text-sm mt-1">{plan.ideas_count} ideas · {approved} approved</p>
        </div>
        <div className="flex gap-2">
          {plan.status === 'voting' && (
            <>
              <button onClick={handlePropose} disabled={acting} className="border border-border text-text-dim text-sm px-4 py-2 rounded hover:text-text transition-colors disabled:opacity-50">
                Propose Ideas
              </button>
              <button onClick={handleFinalize} disabled={acting} className="bg-accent text-white text-sm px-4 py-2 rounded hover:bg-accent-dim transition-colors disabled:opacity-50">
                Finalize
              </button>
            </>
          )}
          {plan.status === 'approved' && (
            <button onClick={handleGenerate} disabled={acting} className="bg-accent text-white text-sm px-4 py-2 rounded hover:bg-accent-dim transition-colors disabled:opacity-50">
              Generate Posts
            </button>
          )}
        </div>
      </div>

      {plan.ideas?.length > 0 ? (
        <div className="space-y-2">
          {plan.ideas.map((idea) => (
            <div key={idea.id} className="bg-surface border border-border rounded-lg px-5 py-4">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="font-mono text-text-dim text-[10px]">D{idea.day}</span>
                    <StatusBadge status={idea.status} />
                    {idea.category && <span className="text-[10px] text-text-muted uppercase tracking-wider">{idea.category}</span>}
                  </div>
                  <div className="text-sm font-medium">{idea.title}</div>
                  {idea.angle && <p className="text-xs text-text-dim mt-0.5">{idea.angle}</p>}
                  {idea.vote_note && <p className="text-xs text-text-muted mt-1 italic">Note: {idea.vote_note}</p>}
                  {idea.post_id && (
                    <button onClick={() => navigate(`/posts/${idea.post_id}`)} className="text-xs text-accent hover:underline mt-1">
                      View post #{idea.post_id} &rarr;
                    </button>
                  )}
                </div>
                {plan.status === 'voting' && idea.status === 'voting' && (
                  <div className="flex items-center gap-2 ml-4 shrink-0">
                    <input
                      placeholder="Note..."
                      value={note[idea.id] || ''}
                      onChange={(e) => setNote({ ...note, [idea.id]: e.target.value })}
                      className="w-28 bg-bg border border-border rounded px-2 py-1 text-xs text-text outline-none focus:border-accent"
                    />
                    <button onClick={() => handleVote(idea.id, 'approve')} disabled={acting} className="px-3 py-1 text-xs bg-green/20 text-green border border-green/30 rounded hover:bg-green/30 transition-colors">
                      ✓
                    </button>
                    <button onClick={() => handleVote(idea.id, 'reject')} disabled={acting} className="px-3 py-1 text-xs bg-accent/20 text-accent border border-accent/30 rounded hover:bg-accent/30 transition-colors">
                      ✕
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="text-text-dim text-sm text-center py-16 border border-dashed border-border rounded-lg">
          No ideas yet. Click "Propose Ideas" to generate.
        </div>
      )}
    </div>
  );
}
