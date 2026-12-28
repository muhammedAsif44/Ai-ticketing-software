import { queryOptions } from '@tanstack/react-query'
import {
  Building2,
  FolderKanban,
  LayoutDashboard,
  type LucideIcon,
  Settings,
  Ticket,
  Users,
} from 'lucide-react'
import { ApiError, hasSession } from './api/client'
import { type CurrentUser, me, type UserRole } from './api/gen'

export type Role = UserRole

export const meQuery = queryOptions({
  queryKey: ['me'],
  queryFn: async () => {
    // Not signed in on this browser: answer at once, no 401s in the console.
    if (!hasSession()) throw new ApiError(401, 'Not signed in.')
    return (await me()).data
  },
  retry: false,
  staleTime: 5 * 60 * 1000,
})

export const ROLE_LABEL: Record<Role, string> = {
  ADMIN: 'Admin',
  AGENT: 'Support staff',
  CUSTOMER: 'Customer',
}

export type NavItem = {
  to: '/' | '/tickets' | '/customers' | '/projects' | '/users' | '/settings'
  label: string
  icon: LucideIcon
  roles: readonly Role[]
}

const STAFF = ['ADMIN', 'AGENT'] as const
const EVERYONE = ['ADMIN', 'AGENT', 'CUSTOMER'] as const

/** The left menu. A page's own guard uses the same roles (see canSee). */
export const NAV_ITEMS: readonly NavItem[] = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, roles: EVERYONE },
  { to: '/tickets', label: 'Tickets', icon: Ticket, roles: EVERYONE },
  { to: '/customers', label: 'Customers', icon: Building2, roles: STAFF },
  { to: '/projects', label: 'Projects', icon: FolderKanban, roles: STAFF },
  { to: '/users', label: 'Users', icon: Users, roles: ['ADMIN'] },
  { to: '/settings', label: 'Settings', icon: Settings, roles: ['ADMIN'] },
]

export function canSee(user: CurrentUser, to: NavItem['to']): boolean {
  const item = NAV_ITEMS.find((i) => i.to === to)
  return item !== undefined && item.roles.includes(user.role)
}

/** Only allow redirects inside this app, never to another site. */
export function safeRedirect(target: string | undefined): string {
  if (!target || !target.startsWith('/') || target.startsWith('//')) return '/'
  return target
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')
}
