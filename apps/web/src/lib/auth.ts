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

/** Every page that has its own menu entry. */
export type AppPath = '/' | '/tickets' | '/customers' | '/projects' | '/settings/users'

export type NavLink = {
  to: AppPath
  label: string
  icon: LucideIcon
  roles: readonly Role[]
}

/** A menu section that opens and closes, with its pages underneath. */
export type NavGroup = {
  id: string
  label: string
  icon: LucideIcon
  children: readonly NavLink[]
}

export type NavEntry = NavLink | NavGroup

export function isNavGroup(entry: NavEntry): entry is NavGroup {
  return 'children' in entry
}

const STAFF = ['ADMIN', 'AGENT'] as const
const EVERYONE = ['ADMIN', 'AGENT', 'CUSTOMER'] as const

/**
 * The left menu. A page's own guard uses the same roles (see canSee).
 * New pages go inside the section they belong to, e.g. Roles under Settings.
 */
export const NAV: readonly NavEntry[] = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, roles: EVERYONE },
  { to: '/tickets', label: 'Tickets', icon: Ticket, roles: EVERYONE },
  {
    id: 'customers',
    label: 'Customers',
    icon: Building2,
    children: [
      { to: '/customers', label: 'All customers', icon: Building2, roles: STAFF },
      { to: '/projects', label: 'Projects', icon: FolderKanban, roles: STAFF },
    ],
  },
  {
    id: 'settings',
    label: 'Settings',
    icon: Settings,
    children: [{ to: '/settings/users', label: 'Users', icon: Users, roles: ['ADMIN'] }],
  },
]

const NAV_LINKS: readonly NavLink[] = NAV.flatMap((entry) =>
  isNavGroup(entry) ? entry.children : [entry],
)

/** The menu as this user sees it: only pages they may open, and sections that still have one. */
export function navFor(user: CurrentUser): NavEntry[] {
  return NAV.flatMap((entry): NavEntry[] => {
    if (!isNavGroup(entry)) return entry.roles.includes(user.role) ? [entry] : []
    const children = entry.children.filter((child) => child.roles.includes(user.role))
    return children.length > 0 ? [{ ...entry, children }] : []
  })
}

export function canSee(user: CurrentUser, to: AppPath): boolean {
  const link = NAV_LINKS.find((l) => l.to === to)
  return link !== undefined && link.roles.includes(user.role)
}

/** True when this menu link is the current page or one of its detail pages. */
export function isActivePath(pathname: string, to: AppPath): boolean {
  return to === '/' ? pathname === '/' : pathname === to || pathname.startsWith(`${to}/`)
}

/** Where the current page sits in the menu, for the top bar: section (if any) and page. */
export function navTrail(pathname: string): { section?: string; page: string } | null {
  for (const entry of NAV) {
    if (isNavGroup(entry)) {
      const child = entry.children.find((c) => isActivePath(pathname, c.to))
      if (child) return { section: entry.label, page: child.label }
    } else if (isActivePath(pathname, entry.to)) {
      return { page: entry.label }
    }
  }
  return null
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
