import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { ScoreBadge } from '../components/lead/badges';
import DraftEditor from '../components/lead/DraftEditor';

/** Review queue — every AI-drafted first email waits here for a human. */
export default function Review() {
  const [drafts, setDrafts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [busyId, setBusyId] = useState(null);

  const load = () => {
    setLoading(true);
    api.pendingDrafts()
      .then((r) => setDrafts(r.data))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(load, []);

  const [emailConfigured, setEmailConfigured] = useState(true);
  useEffect(() => {
    api.emailSettings().then((r) => setEmailConfigured(r.data.configured)).catch(() => {});
  }, []);

  const approve = async (draft, edited) => {
    setBusyId(draft.id);
    setError(null);
    try {
      await api.approveDraft(draft.id, edited);
      setNotice(`Approved — email sent to ${draft.lead_name}`);
      load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  };

  const reject = async (draft) => {
    const note = window.prompt('Why reject this draft? (helps improve the next one)');
    if (note === null) return;
    setBusyId(draft.id);
    try {
      await api.rejectDraft(draft.id, { note });
      load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="p-8 max-w-[900px]">
      <div className="mb-6">
        <h1 className="text-xl font-semibold tracking-tight">Email review</h1>
        <p className="text-text-dim text-sm mt-1">
          Nothing goes out without a human here. Approve as-is, edit, or reject.
        </p>
      </div>

      {!emailConfigured && (
        <div className="bg-accent/10 border border-accent/30 text-text text-sm rounded-lg px-4 py-3 mb-6">
          <span className="text-accent font-medium">Email sending is not configured yet</span>
          <span className="text-text-dim"> — drafts can be reviewed but approvals will fail until </span>
          <span className="font-mono text-[12px]">RESEND_API_KEY</span>
          <span className="text-text-dim"> and </span>
          <span className="font-mono text-[12px]">RESEND_FROM</span>
          <span className="text-text-dim"> are set. </span>
          <Link to="/settings" className="text-accent hover:underline">Configure email →</Link>
        </div>
      )}

      {notice && <div className="bg-green/10 border border-green/30 text-green text-sm rounded-lg px-4 py-3 mb-6">{notice}</div>}
      {error && <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-6">{error}</div>}

      {loading ? (
        <div className="flex items-center justify-center h-48 text-text-dim text-sm">
          <span className="inline-block w-1.5 h-1.5 rounded-full bg-accent animate-pulse mr-2" /> Loading...
        </div>
      ) : drafts.length === 0 ? (
        <div className="text-center py-24 text-text-dim text-sm">
          Queue is clear. New drafts appear here as the agent writes them.
        </div>
      ) : (
        <div className="space-y-5">
          {drafts.map((d) => (
            <div key={d.id} className="bg-surface border border-border rounded-xl p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <Link to={`/leads/${d.lead_id}`} className="text-text font-medium hover:text-accent transition-colors">{d.lead_name}</Link>
                  <span className="text-text-muted text-[12px] ml-2">{d.lead_domain}</span>
                </div>
                <ScoreBadge score={d.fit_score} />
              </div>
              <DraftEditor draft={d} onApprove={approve} onReject={reject} busy={busyId === d.id} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
