import { useEffect, useState } from 'react';
import { CheckRow } from './badges';

/**
 * Editable first-email draft with compliance checks and approve/reject.
 * Used in the Review queue and on the lead page.
 */
export default function DraftEditor({ draft, onApprove, onReject, busy }) {
  const [subject, setSubject] = useState(draft.subject || '');
  const [body, setBody] = useState(draft.body || '');
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    setSubject(draft.subject || '');
    setBody(draft.body || '');
    setDirty(false);
  }, [draft.id]);

  const checks = draft.rule_check || {};

  return (
    <div className="space-y-4">
      <div>
        <label className="text-[10px] text-text-muted uppercase tracking-widest font-medium block mb-1.5">Subject</label>
        <input
          className="w-full bg-surface-2 border border-border rounded-lg px-3 py-2 text-sm text-text outline-none focus:border-accent transition-colors"
          value={subject}
          onChange={(e) => { setSubject(e.target.value); setDirty(true); }}
        />
      </div>

      <div>
        <label className="text-[10px] text-text-muted uppercase tracking-widest font-medium block mb-1.5">Body</label>
        <textarea
          className="w-full bg-surface-2 border border-border rounded-lg px-3 py-2.5 text-sm text-text leading-relaxed outline-none focus:border-accent transition-colors min-h-[220px] resize-y"
          value={body}
          onChange={(e) => { setBody(e.target.value); setDirty(true); }}
        />
      </div>

      <div className="bg-surface-2 border border-border rounded-lg p-3 space-y-1.5">
        <div className="text-[10px] text-text-muted uppercase tracking-widest font-medium mb-1">Rule checks</div>
        <CheckRow label="No price or pricing language" ok={checks.no_price !== false} />
        <CheckRow label="Every claim traced to a source" ok={checks.grounded !== false} />
        <CheckRow label="Contact not on blocklist" ok={checks.not_blocked !== false} />
        {(draft.grounding || []).length > 0 && (
          <details className="pt-1">
            <summary className="text-[11px] text-text-dim cursor-pointer hover:text-text">Sources behind the claims ({draft.grounding.length})</summary>
            <ul className="mt-2 space-y-1.5">
              {draft.grounding.map((g, i) => (
                <li key={i} className="text-[11px] text-text-dim leading-snug">
                  <span className="text-text-muted">“{g.claim}”</span>
                  {' → '}
                  <a href={g.source_url} target="_blank" rel="noreferrer" className="text-blue hover:underline break-all">{g.source_url}</a>
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>

      {dirty && (
        <div className="text-[11px] text-yellow">You edited this draft — approval sends your edited version.</div>
      )}

      <div className="flex items-center gap-2">
        <button
          disabled={busy}
          onClick={() => onApprove(draft, { subject, body })}
          className="flex-1 bg-green/10 border border-green/30 text-green rounded-lg px-4 py-2.5 text-sm font-medium hover:bg-green/20 transition-colors disabled:opacity-50"
        >
          Approve &amp; send
        </button>
        <button
          disabled={busy}
          onClick={() => onReject(draft)}
          className="bg-accent/10 border border-accent/30 text-accent rounded-lg px-4 py-2.5 text-sm font-medium hover:bg-accent/20 transition-colors disabled:opacity-50"
        >
          Reject
        </button>
      </div>
    </div>
  );
}
