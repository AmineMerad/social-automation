export function ScoreBadge({ score }) {
  if (score === null || score === undefined) {
    return <span className="text-text-muted text-xs">unscored</span>;
  }
  const color =
    score >= 70 ? 'text-green border-green/30 bg-green/5'
    : score >= 40 ? 'text-yellow border-yellow/30 bg-yellow/5'
    : 'text-accent border-accent/30 bg-accent/5';
  return (
    <span className={`inline-flex items-center justify-center rounded-lg border px-2 py-0.5 text-xs font-semibold ${color}`}>
      {score}
      <span className="text-[10px] font-normal opacity-60 ml-0.5">/100</span>
    </span>
  );
}

const LEAD_STATUS_STYLES = {
  new: 'bg-surface-2 text-text-muted border border-border',
  researching: 'bg-blue/5 text-blue border border-blue/20',
  researched: 'bg-blue/5 text-blue border border-blue/20',
  qualified: 'bg-green/5 text-green border border-green/20',
  disqualified: 'bg-surface-2 text-text-muted border border-border',
  awaiting_approval: 'bg-yellow/5 text-yellow border border-yellow/20',
  approved: 'bg-green/5 text-green border border-green/20',
  sent: 'bg-blue/5 text-blue border border-blue/20',
  in_conversation: 'bg-blue/5 text-blue border border-blue/20',
  booked: 'bg-green/5 text-green border border-green/20',
  needs_human: 'bg-accent/5 text-accent border border-accent/20',
  unsubscribed: 'bg-surface-2 text-text-muted border border-border',
  closed: 'bg-surface-2 text-text-muted border border-border',
};

export function LeadStatusBadge({ status }) {
  const cls = LEAD_STATUS_STYLES[status] || 'bg-surface-2 text-text-dim border border-border';
  return (
    <span className={`inline-block rounded-lg px-2 py-0.5 text-[11px] ${cls}`}>
      {(status || 'unknown').replace(/_/g, ' ')}
    </span>
  );
}

export function CheckRow({ label, ok, hint }) {
  return (
    <div className="flex items-center gap-2 text-[11px]">
      <span className={`w-1.5 h-1.5 rounded-full ${ok ? 'bg-green' : 'bg-accent'}`} />
      <span className={ok ? 'text-text-dim' : 'text-accent font-medium'}>{label}</span>
      {hint && !ok && <span className="text-text-muted">— {hint}</span>}
    </div>
  );
}
