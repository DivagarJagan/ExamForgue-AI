import { BookOpenCheck, X } from 'lucide-react';
import { NAV_ITEMS } from '../../config/navigation';
import type { HealthResponse, NavRouteId } from '../../types/domain';
import { cn } from '../../utils/format';
import { StatusDot } from '../ui/StatusDot';

interface SidebarProps {
  activeRoute: NavRouteId;
  onSelectRoute: (route: NavRouteId) => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  health: HealthResponse | null;
  healthState: 'loading' | 'connected' | 'offline';
}

export function Sidebar({
  activeRoute,
  onSelectRoute,
  mobileOpen,
  onCloseMobile,
  health,
  healthState,
}: SidebarProps) {
  const handleSelect = (route: NavRouteId) => {
    onSelectRoute(route);
    onCloseMobile();
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-surface border-r border-line">
      {/* Brand header */}
      <div className="flex h-16 items-center justify-between px-5 border-b border-line">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-ink text-white">
            <BookOpenCheck className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <div className="text-[14px] font-semibold tracking-[-0.01em] text-ink leading-tight">
              ExamForge AI
            </div>
            <div className="text-[11px] text-ink-muted leading-tight">Academic QA Suite</div>
          </div>
        </div>
        <button
          type="button"
          onClick={onCloseMobile}
          className="rounded-md p-1.5 text-ink-muted hover:bg-subtle hover:text-ink lg:hidden focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
          aria-label="Close navigation menu"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Navigation list */}
      <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto px-3 py-4">
        <div className="px-2.5 pb-2 text-[10px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
          Workspace
        </div>
        <ul className="space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeRoute === item.id;
            return (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => handleSelect(item.id)}
                  aria-current={isActive ? 'page' : undefined}
                  className={cn(
                    'group flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40',
                    isActive
                      ? 'bg-accent-soft text-accent'
                      : 'text-ink-secondary hover:bg-subtle hover:text-ink',
                  )}
                >
                  <Icon
                    className={cn(
                      'h-4 w-4 shrink-0 transition-colors',
                      isActive ? 'text-accent' : 'text-ink-muted group-hover:text-ink',
                    )}
                    aria-hidden="true"
                  />
                  <div className="min-w-0 flex-1">
                    <div
                      className={cn(
                        'truncate text-[13px] leading-4',
                        isActive ? 'font-semibold' : 'font-medium',
                      )}
                    >
                      {item.label}
                    </div>
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      </nav>

      {/* Footer workspace block */}
      <div className="border-t border-line p-4 space-y-2">
        <div className="flex items-center justify-between text-xs">
          <span className="font-medium text-ink-secondary">Workspace Status</span>
          {healthState === 'connected' ? (
            <StatusDot tone="emerald" label="Ready" />
          ) : healthState === 'loading' ? (
            <StatusDot tone="amber" label="Syncing" />
          ) : (
            <StatusDot tone="neutral" label="Offline" />
          )}
        </div>
        <div className="flex items-center justify-between text-[11px] text-ink-muted">
          <span>Edition</span>
          <span className="text-ink-secondary">Academic QA Suite</span>
        </div>
        <div className="flex items-center justify-between text-[11px] text-ink-muted">
          <span>Version</span>
          <span className="font-mono text-[10px] text-ink-secondary">
            v{health?.version ?? '1.0.0'}
          </span>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop rail */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:block lg:w-64">
        {sidebarContent}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 bg-ink/30 backdrop-blur-[1px] transition-opacity"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <div className="relative w-64 max-w-[82vw] h-full shadow-xl">{sidebarContent}</div>
        </div>
      ) : null}
    </>
  );
}
