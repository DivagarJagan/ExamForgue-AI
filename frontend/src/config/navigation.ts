import { FileText, FileUp, LayoutDashboard } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { NavRouteId } from '../types/domain';

export interface NavItem {
  id: NavRouteId;
  label: string;
  subtitle: string;
  icon: LucideIcon;
}

export const NAV_ITEMS: NavItem[] = [
  { id: 'dashboard', label: 'Overview', subtitle: 'About ExamForge AI', icon: LayoutDashboard },
  {
    id: 'workspace',
    label: 'Upload & Download',
    subtitle: 'Documents, generate & export',
    icon: FileUp,
  },
  { id: 'studio', label: 'Paper Preview', subtitle: 'View, validate & edit', icon: FileText },
];
