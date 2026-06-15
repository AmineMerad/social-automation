import { useEffect, useState } from 'react';
import { api } from '../api/client';
import StatsCard from '../components/StatsCard';
import StatusBadge from '../components/StatusBadge';
import PlatformIcon from '../components/PlatformIcon';
import { Link } from 'react-router-dom';

function formatDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.stats()
      .then((r) => setStats(r.data))
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div className="p-8 max-w-[1280px]">
      <div className="flex items-center justify-between mb-8">
        <div>
          <div className="flex items-center gap-2">
            <span className="w-1.5 h-1.5 rounded-full bg-accent shadow-[0_0_6px_rgba(220,38,38,0.6)]" />
            <h1 className="text-xl font-semibold tracking-tight">Dashboard</h1>
          </div>
          <p className="text-text-dim text-sm mt-1.5 ml-[14px]">Social automation agent overview</p>
        </div>
        {stats?.current_plan && (
          <div className="flex items-center gap-3 text-sm bg-surface border border-border rounded-lg px-4 py-2.5 hover:border-accent/20 transition-colors">
            <span className="text-text-dim">Plan</span>
            <span className="font-medium">{stats.current_plan.month}/{stats.current_plan.year}</span>
            <StatusBadge status={stats.current_plan.status} />
            <span className="text-text-dim text-xs">{stats.current_plan.approved}<span className="text-text-muted">/{stats.current_plan.needed}</span> approved</span>
          </div>
        )}
      </div>

      {error && (
        <div className="bg-accent/10 border border-accent/30 text-accent text-sm rounded-lg px-4 py-3 mb-6">
          <span className="inline-flex items-center gap-2">
            <svg className="w-4 h-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><line x1="12" y1="8" x2="12" y2="12" /><line x1="12" y1="16" x2="12.01" y2="16" /></svg>
            {error}
          </span>
        </div>
      )}

      {stats ? (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-10">
            <StatsCard label="Total Posts" value={stats.total_posts} large />
            <StatsCard label="Published / Month" value={stats.published_this_month} accent large />
            <StatsCard label="Scheduled" value={stats.scheduled} large />
            <StatsCard label="Drafts" value={stats.drafts} large />
            <StatsCard label="Failed" value={stats.failed} accent large />
            <StatsCard label="Connected Platforms" value={stats.connected_platforms} large />
            <div className="bg-surface border border-border rounded-lg p-4 col-span-2">
              <div className="text-[11px] text-text-dim uppercase tracking-widest font-medium">Next Scheduled</div>
              <div className="mt-1 font-mono text-base font-medium text-yellow/80">
                {formatDate(stats.next_scheduled)}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <QuickLink to="/posts?status=draft" label="Drafts — generate videos" count={stats.drafts} />
            <QuickLink to="/posts?status=video_ready" label="Ready to publish" accent />
            <QuickLink to="/posts?status=scheduled" label="Scheduled posts" count={stats.scheduled} />
            <QuickLink to="/posts?status=failed" label="Failed — needs attention" count={stats.failed} accent />
          </div>
        </>
      ) : (
        <div className="flex items-center justify-center h-64 text-text-dim text-sm">
          <div className="flex items-center gap-2">
            <span className="inline-block w-1.5 h-1.5 rounded-full bg-accent animate-pulse" />
            Loading stats...
          </div>
        </div>
      )}
    </div>
  );
}

function QuickLink({ to, label, count, accent }) {
  return (
    <Link
      to={to}
      className={`flex items-center justify-between bg-surface border border-border rounded-lg px-5 py-4 hover:bg-surface-2 hover:border-accent/20 transition-all group ${
        accent && count > 0 ? 'border-accent/20' : ''
      }`}
    >
      <span className="text-sm text-text-dim group-hover:text-text transition-colors">{label}</span>
      {count !== undefined ? (
        <span className={`font-mono text-lg font-medium transition-colors ${accent && count > 0 ? 'text-accent group-hover:text-accent' : 'text-text'}`}>
          {count}
        </span>
      ) : (
        <span className="text-accent text-xs font-medium group-hover:underline">View &rarr;</span>
      )}
    </Link>
  );
}
