import { Menu, RefreshCw } from 'lucide-react';
import { NAV_ITEMS } from '../../config/navigation';
import type { NavRouteId } from '../../types/domain';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { StatusDot } from '../ui/StatusDot';

interface TopbarProps {
  activeRoute: NavRouteId;
  onOpenMobileMenu: () => void;
  healthState: 'loading' | 'connected' | 'offline';
  onRefreshHealth: () => void;
}

export function Topbar({
  activeRoute,
  onOpenMobileMenu,
  healthState,
  onRefreshHealth,
}: TopbarProps) {
  const current = NAV_ITEMS.find((item) => item.id === activeRoute) ?? NAV_ITEMS[0];

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-line bg-canvas/95 px-4 sm:px-6 lg:px-8 backdrop-blur-sm">
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-line bg-surface text-ink-secondary hover:bg-subtle hover:text-ink lg:hidden focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
          aria-label="Open navigation menu"
        >
          <Menu className="h-4 w-4" />
        </button>

        <div className="flex items-center gap-2 min-w-0 text-sm">
          <span className="hidden sm:inline text-ink-muted">ExamForge AI</span>
          <span className="hidden sm:inline text-line-strong">/</span>
          <span className="truncate font-medium text-ink">{current.label}</span>
          <Badge variant="indigo" className="hidden md:inline-flex ml-1">
            Academic Suite
          </Badge>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div className="hidden sm:flex items-center gap-2 rounded-md border border-line bg-surface px-2.5 py-1">
          <StatusDot
            tone={
              healthState === 'connected'
                ? 'emerald'
                : healthState === 'loading'
                  ? 'amber'
                  : 'neutral'
            }
            label={
              healthState === 'connected'
                ? 'Ready'
                : healthState === 'loading'
                  ? 'Syncing'
                  : 'Offline'
            }
          />
        </div>
        <Button
          variant="ghost"
          size="sm"
          onClick={onRefreshHealth}
          aria-label="Refresh workspace"
          title="Refresh workspace"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${healthState === 'loading' ? 'animate-spin' : ''}`}
            aria-hidden="true"
          />
          <span className="hidden sm:inline">Refresh</span>
        </Button>
      </div>
    </header>
  );
}
