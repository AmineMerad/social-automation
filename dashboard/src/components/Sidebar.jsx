import { NavLink } from 'react-router-dom';

const NAV = [
  { to: '/', label: 'Dashboard', icon: '▤' },
  { to: '/posts', label: 'Posts', icon: '☰' },
  { to: '/plans', label: 'Plans', icon: '◫' },
  { to: '/assets', label: 'Assets', icon: '◰' },
  { to: '/platforms', label: 'Platforms', icon: '◉' },
];

export default function Sidebar() {
  return (
    <aside className="fixed left-0 top-0 bottom-0 w-[200px] bg-surface border-r border-border flex flex-col z-10">
      <div className="h-14 flex items-center px-5 border-b border-border">
        <span className="text-accent text-lg font-bold tracking-tight">SOCIAL</span>
        <span className="text-text-dim text-lg font-light ml-1">auto</span>
      </div>

      <nav className="flex-1 py-4 px-3 space-y-1">
        {NAV.map(({ to, label, icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded text-sm transition-all duration-150 ${
                isActive
                  ? 'bg-accent-glow text-accent font-medium'
                  : 'text-text-dim hover:text-text hover:bg-surface-2'
              }`
            }
          >
            <span className="w-5 text-center text-xs">{icon}</span>
            {label}
          </NavLink>
        ))}
      </nav>

      <div className="px-5 py-4 border-t border-border">
        <div className="text-[10px] text-text-muted uppercase tracking-widest">v0.1.0</div>
        <div className="text-[10px] text-text-muted mt-0.5">API · localhost:8000</div>
      </div>
    </aside>
  );
}
