export default function StatsCard({ label, value, accent, large }) {
  return (
    <div className="bg-surface border border-border rounded-lg p-4">
      <div className="text-[11px] text-text-dim uppercase tracking-widest font-medium">{label}</div>
      <div
        className={`mt-1 font-mono font-medium tracking-tight ${
          accent ? 'text-accent' : 'text-text'
        } ${large ? 'text-3xl' : 'text-2xl'}`}
      >
        {value ?? '—'}
      </div>
    </div>
  );
}
