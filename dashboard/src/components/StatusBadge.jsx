const STATUS_STYLES = {
  draft: 'bg-surface-2 text-text-dim border border-border',
  video_pending: 'bg-yellow/5 text-yellow border border-yellow/20',
  video_generating: 'bg-blue/5 text-blue border border-blue/20',
  video_ready: 'bg-green/5 text-green border border-green/20',
  video_failed: 'bg-accent/5 text-accent border border-accent/20',
  scheduled: 'bg-yellow/5 text-yellow border border-yellow/20',
  publishing: 'bg-blue/5 text-blue border border-blue/20',
  published: 'bg-green/5 text-green border border-green/20',
  failed: 'bg-accent/5 text-accent border border-accent/20',
  skipped: 'bg-surface-2 text-text-muted border border-border',
  pending: 'bg-yellow/5 text-yellow border border-yellow/20',
  approved: 'bg-green/5 text-green border border-green/20',
  rejected: 'bg-accent/5 text-accent border border-accent/20',
  generating: 'bg-blue/5 text-blue border border-blue/20',
  voting: 'bg-yellow/5 text-yellow border border-yellow/20',
};

const STATUS_DOTS = {
  draft: 'bg-text-dim',
  video_pending: 'bg-yellow',
  video_generating: 'bg-blue',
  video_ready: 'bg-green',
  video_failed: 'bg-accent',
  scheduled: 'bg-yellow',
  publishing: 'bg-blue',
  published: 'bg-green',
  failed: 'bg-accent',
  skipped: 'bg-text-muted',
  pending: 'bg-yellow',
  approved: 'bg-green',
  rejected: 'bg-accent',
  generating: 'bg-blue',
  voting: 'bg-yellow',
};

export default function StatusBadge({ status, label }) {
  const style = STATUS_STYLES[status] || 'bg-surface-2 text-text-dim border border-border';
  const dot = STATUS_DOTS[status] || 'bg-text-dim';
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 text-[11px] font-medium tracking-wider uppercase rounded-full ${style}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${dot} ${status === 'publishing' || status === 'video_generating' || status === 'generating' ? 'animate-pulse' : ''}`} />
      {label || status.replace(/_/g, ' ')}
    </span>
  );
}
