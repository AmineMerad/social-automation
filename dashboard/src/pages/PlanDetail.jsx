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
  const [ideaForm, setIdeaForm] = useState({ title: '', angle: '', category: '', day: '' });
  const [showAddIdea, setShowAddIdea] = useState(false);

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
      const r = await api.plan(id);   // reload so generated posts show up
      setPlan(r.data);
    } catch (e) { setError(e.message); }
    setActing(false);
  };

  const handleAddIdea = async () => {
    if (!ideaForm.title.trim()) return;
    setActing(true);
    try {
      await api.addIdea(id, {
        title: ideaForm.title,
        angle: ideaForm.angle,
        category: ideaForm.category,
        day: ideaForm.day ? Number(ideaForm.day) : undefined,
      });
      setIdeaForm({ title: '', angle: '', category: '', day: '' });
      const r = await api.plan(id);
      setPlan(r.data);
    } catch (e) { setError(e.message); }
    setActing(false);
  };

  if (error) return <div className="p-8"><div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3">
    <span className="inline-flex items-center gap-2">
      <svg className="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><line x1="12" y1="8" x2="12" y2="12" /><line x1="12" y1="16" x2="12.01" y2="16" /></svg>
      {error}
    </span>
  </div></div>;
  if (!plan) return <div className="p-8 flex items-center justify-center h-48 text-text-dim"><span className="inline-block w-1.5 h-1.5 rounded-full bg-accent animate-pulse mr-2" /> Loading...</div>;

  const approved = plan.ideas?.filter((i) => i.status === 'approved').length || 0;

  return (
    <div className="p-8 max-w-[960px]">
      <button onClick={() => navigate('/plans')} className="text-text-dim text-sm hover:text-text mb-6 flex items-center gap-1.5 transition-colors">&larr; <span>Back to plans</span></button>

      <div className="flex items-start justify-between mb-8">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <h1 className="text-xl font-semibold tracking-tight">Plan {plan.month}/{plan.year}</h1>
            <StatusBadge status={plan.status} />
          </div>
          <p className="text-text-dim text-sm mt-1">{plan.ideas_count} ideas · <span className="text-green">{approved} approved</span></p>
        </div>
        <div className="flex gap-2">
          {plan.status === 'voting' && (
            <>
              <button onClick={handlePropose} disabled={acting} className="border border-border text-text-dim text-sm px-4 py-2 rounded-lg hover:text-text hover:border-text-muted transition-all disabled:opacity-50">
                Propose with AI
              </button>
              <button onClick={() => setShowAddIdea(!showAddIdea)} className="border border-border text-text-dim text-sm px-4 py-2 rounded-lg hover:text-text hover:border-text-muted transition-all">
                {showAddIdea ? 'Close form' : '+ Add idea'}
              </button>
              <button onClick={handleFinalize} disabled={acting} className="bg-accent text-white text-sm px-5 py-2 rounded-lg hover:bg-accent-dim transition-all disabled:opacity-50 shadow-[0_0_12px_rgba(185,79,59,0.25)]">
                Finalize
              </button>
            </>
          )}
          {plan.status === 'approved' && (
            <button onClick={handleGenerate} disabled={acting} className="bg-accent text-white text-sm px-5 py-2 rounded-lg hover:bg-accent-dim transition-all disabled:opacity-50 shadow-[0_0_12px_rgba(185,79,59,0.25)]">
              {acting ? 'Generating...' : 'Generate Posts'}
            </button>
          )}
        </div>
      </div>

      {showAddIdea && plan.status === 'voting' && (
        <div className="bg-surface border border-border rounded-lg p-5 mb-4 space-y-3">
          <input placeholder="Idea title — e.g. 'The 4-Hour Close'" value={ideaForm.title}
            onChange={(e) => setIdeaForm({ ...ideaForm, title: e.target.value })}
            className="w-full bg-bg border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent transition-colors" />
          <input placeholder="Angle — what take does the post argue?" value={ideaForm.angle}
            onChange={(e) => setIdeaForm({ ...ideaForm, angle: e.target.value })}
            className="w-full bg-bg border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent transition-colors" />
          <div className="grid grid-cols-2 gap-3">
            <input placeholder="Category (optional)" value={ideaForm.category}
              onChange={(e) => setIdeaForm({ ...ideaForm, category: e.target.value })}
              className="w-full bg-bg border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent transition-colors" />
            <input placeholder="Day of month (optional)" type="number" min="1" max="31" value={ideaForm.day}
              onChange={(e) => setIdeaForm({ ...ideaForm, day: e.target.value })}
              className="w-full bg-bg border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-accent transition-colors" />
          </div>
          <button onClick={handleAddIdea} disabled={acting || !ideaForm.title.trim()}
            className="bg-accent text-white text-sm px-5 py-2 rounded-lg hover:bg-accent-dim transition-all disabled:opacity-50">
            {acting ? 'Adding…' : 'Add to plan'}
          </button>
        </div>
      )}

      {plan.ideas?.length > 0 ? (
        <div className="space-y-1.5">
          {plan.ideas.map((idea) => (
            <div key={idea.id} className="bg-surface border border-border rounded-lg px-5 py-4 hover:border-accent/10 transition-colors">
              <div className="flex items-start justify-between">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1 flex-wrap">
                    <span className="font-mono text-text-dim text-[10px] bg-bg px-1.5 py-0.5 rounded">D{idea.day}</span>
                    <StatusBadge status={idea.status} />
                    {idea.category && <span className="text-[10px] text-text-muted uppercase tracking-wider">{idea.category}</span>}
                  </div>
                  <div className="text-sm font-medium">{idea.title}</div>
                  {idea.angle && <p className="text-xs text-text-dim mt-0.5 leading-relaxed">{idea.angle}</p>}
                  {idea.vote_note && <p className="text-xs text-text-muted mt-1 italic">Note: {idea.vote_note}</p>}
                  {idea.post_id && (
                    <button onClick={() => navigate(`/posts/${idea.post_id}`)} className="text-xs text-accent hover:underline mt-1 inline-flex items-center gap-1">
                      View post #{idea.post_id} &rarr;
                    </button>
                  )}
                </div>
                {plan.status === 'voting' && idea.status === 'voting' && (
                  <div className="flex items-center gap-1.5 ml-4 shrink-0">
                    <input
                      placeholder="Note..."
                      value={note[idea.id] || ''}
                      onChange={(e) => setNote({ ...note, [idea.id]: e.target.value })}
                      className="w-24 bg-bg border border-border rounded px-2 py-1 text-xs text-text outline-none focus:border-accent transition-colors"
                    />
                    <button
                      onClick={() => handleVote(idea.id, 'approve')}
                      disabled={acting}
                      className="px-2.5 py-1 text-xs bg-green/10 text-green border border-green/20 rounded-lg hover:bg-green/20 transition-all"
                      title="Approve"
                    >
                      <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><polyline points="20 6 9 17 4 12" /></svg>
                    </button>
                    <button
                      onClick={() => handleVote(idea.id, 'reject')}
                      disabled={acting}
                      className="px-2.5 py-1 text-xs bg-accent/10 text-accent border border-accent/20 rounded-lg hover:bg-accent/20 transition-all"
                      title="Reject"
                    >
                      <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg>
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="text-text-dim text-sm text-center py-16 border border-dashed border-border rounded-lg">
          No ideas yet. Use <span className="text-text font-medium">&ldquo;Propose with AI&rdquo;</span> or <span className="text-text font-medium">&ldquo;+ Add idea&rdquo;</span> to get started.
        </div>
      )}
    </div>
  );
}
