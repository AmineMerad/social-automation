import { NavLink } from 'react-router-dom';

const NAV = [
  {
    to: '/leads', label: 'Leads',
    icon: () => (
      <svg className="w-[18px] h-[18px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
        <circle cx="11" cy="11" r="8" /><path d="m21 21-4.35-4.35" />
        <path d="M8 12l2.5 2.5L15 9" />
      </svg>
    ),
  },
  {
    to: '/review', label: 'Email review',
    icon: () => (
      <svg className="w-[18px] h-[18px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
        <polyline points="14 2 14 8 20 8" /><line x1="16" y1="13" x2="8" y2="13" /><line x1="16" y1="17" x2="8" y2="17" />
      </svg>
    ),
  },
  {
    to: '/conversations', label: 'Inbox',
    icon: () => (
      <svg className="w-[18px] h-[18px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      </svg>
    ),
  },
  {
    to: '/plans', label: 'Content',
    icon: () => (
      <svg className="w-[18px] h-[18px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
        <path d="M12 20h9" /><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z" />
      </svg>
    ),
  },
  {
    to: '/calls', label: 'Calls',
    icon: () => (
      <svg className="w-[18px] h-[18px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
        <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
        <line x1="16" y1="2" x2="16" y2="6" />
        <line x1="8" y1="2" x2="8" y2="6" />
        <line x1="3" y1="10" x2="21" y2="10" />
      </svg>
    ),
  },
  {
    to: '/runs', label: 'Run history',
    icon: () => (
      <svg className="w-[18px] h-[18px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
        <circle cx="12" cy="12" r="10" />
        <polyline points="12 6 12 12 16 14" />
      </svg>
    ),
  },
  {
    to: '/settings', label: 'Settings',
    icon: () => (
      <svg className="w-[18px] h-[18px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
        <circle cx="12" cy="12" r="3" />
        <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.01a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h.01a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
      </svg>
    ),
  },
  {
    to: '/', label: 'Dashboard',
    icon: () => (
      <svg className="w-[18px] h-[18px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
        <rect x="3" y="3" width="7" height="7" rx="1" />
        <rect x="14" y="3" width="7" height="7" rx="1" />
        <rect x="3" y="14" width="7" height="7" rx="1" />
        <rect x="14" y="14" width="7" height="7" rx="1" />
      </svg>
    ),
  },
];

export default function Sidebar() {
  return (
    <aside className="fixed left-0 right-0 top-0 md:right-auto md:bottom-0 md:w-[220px] bg-surface border-b md:border-b-0 md:border-r border-border flex flex-col z-10">
      <div className="h-14 shrink-0 flex items-center gap-3 px-5 border-b border-border">
        <span className="w-2 h-2 rounded-full bg-accent shadow-[0_0_6px_rgba(185,79,59,0.35)]" />
        <span className="text-accent text-lg font-bold tracking-tight">Ledgerwise</span>
      </div>

      <nav className="flex md:flex-1 overflow-x-auto md:overflow-visible py-2 md:py-4 px-2.5 gap-1 md:block md:space-y-0.5">
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex shrink-0 items-center gap-2 md:gap-3 px-3 py-2 md:py-2.5 rounded-lg text-sm transition-all duration-150 ${
                isActive
                  ? 'bg-accent/10 text-accent font-medium'
                  : 'text-text-dim hover:text-text hover:bg-surface-2'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <span className={`hidden md:inline-flex ${isActive ? 'text-accent' : 'text-text-muted'}`}>{Icon(isActive)}</span>
                {label}
              </>
            )}
          </NavLink>
        ))}

        <div className="hidden md:block px-3 pt-5 pb-1 text-[10px] text-text-muted uppercase tracking-widest font-medium">Content · Ledgerwise</div>
        <NavLink
          to="/plans"
          className={({ isActive }) =>
            `hidden md:flex items-center px-3 py-2 rounded-lg text-sm transition-all duration-150 ${
              isActive
                ? 'bg-surface-2 text-text font-medium'
                : 'text-text-muted hover:text-text-dim hover:bg-surface-2'
            }`
          }
        >
          Ideas &amp; votes
        </NavLink>
      </nav>

      <div className="hidden md:block px-5 py-4 border-t border-border">
        <div className="text-[10px] text-text-muted uppercase tracking-widest font-medium">AI sales agent</div>
        <div className="text-[10px] text-text-muted mt-0.5">API · :8000</div>
      </div>
    </aside>
  );
}
