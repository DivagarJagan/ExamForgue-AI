import { useState } from 'react';
import type { ReactNode } from 'react';
import type { HealthResponse, NavRouteId } from '../../types/domain';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';

interface AppShellProps {
  activeRoute: NavRouteId;
  onSelectRoute: (route: NavRouteId) => void;
  health: HealthResponse | null;
  healthState: 'loading' | 'connected' | 'offline';
  onRefreshHealth: () => void;
  children: ReactNode;
}

export function AppShell({
  activeRoute,
  onSelectRoute,
  health,
  healthState,
  onRefreshHealth,
  children,
}: AppShellProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <Sidebar
        activeRoute={activeRoute}
        onSelectRoute={onSelectRoute}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
        health={health}
        healthState={healthState}
      />

      <div className="flex min-h-screen flex-col lg:pl-64">
        <Topbar
          activeRoute={activeRoute}
          onOpenMobileMenu={() => setMobileOpen(true)}
          healthState={healthState}
          onRefreshHealth={onRefreshHealth}
        />

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <div className="mx-auto w-full max-w-[1220px] animate-fade-in">{children}</div>
        </main>
      </div>
    </div>
  );
}
