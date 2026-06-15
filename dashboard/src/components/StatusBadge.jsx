const STATUS_STYLES = {
  draft: 'border border-border text-text-dim',
  video_pending: 'border border-yellow/30 text-yellow',
  video_generating: 'border border-blue/30 text-blue',
  video_ready: 'border border-green/30 text-green',
  video_failed: 'border border-accent/50 text-accent',
  scheduled: 'border border-yellow/30 text-yellow',
  publishing: 'border border-blue/30 text-blue',
  published: 'border border-green/30 text-green',
  failed: 'border border-accent/50 text-accent',
  skipped: 'border border-border text-text-muted',
  pending: 'border border-yellow/30 text-yellow',
  approved: 'border border-green/30 text-green',
  rejected: 'border border-accent/50 text-accent',
  generating: 'border border-blue/30 text-blue',
  voting: 'border border-yellow/30 text-yellow',
};

const STATUS_ICONS = {
  draft: '○',
  video_pending: '◌',
  video_generating: '◎',
  video_ready: '●',
  video_failed: '✕',
  scheduled: '◷',
  publishing: '◎',
  published: '●',
  failed: '✕',
  skipped: '—',
  pending: '◌',
  approved: '✓',
  rejected: '✕',
  generating: '◎',
  voting: '◷',
};

export default function StatusBadge({ status, label }) {
  const style = STATUS_STYLES[status] || 'border border-border text-text-dim';
  const icon = STATUS_ICONS[status] || '·';
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-[11px] font-medium tracking-wider uppercase ${style} rounded`}>
      <span className="text-[10px]">{icon}</span>
      {label || status.replace(/_/g, ' ')}
    </span>
  );
}
