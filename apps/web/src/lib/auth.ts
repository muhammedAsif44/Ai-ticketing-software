import { t } from '@/lib/i18n'
import { queryOptions } from '@tanstack/react-query'
import {
  Building2,
  CircleAlert,
  FolderTree,
  Grid3x3,
  Layers,
  ListChecks,
  Tags,
  MapPin,
  Network,
  KeyRound,
  LayoutDashboard,
  LifeBuoy,
  type LucideIcon,
  MessageSquareText,
  Settings,
  ShieldCheck,
  Ticket,
  Timer,
  Users,
} from 'lucide-react'
import { ApiError, hasSession } from './api/client'
import { type CurrentUser, me, type UserRole } from './api/gen'

export type Role = UserRole

export const meQuery = queryOptions({
  queryKey: ['me'],
  queryFn: async () => {
    // Not signed in on this browser: answer at once, no 401s in the console.
    if (!hasSession()) throw new ApiError(401, t('Not signed in.'))
    return (await me()).data
  },
  retry: false,
  staleTime: 5 * 60 * 1000,
})

/** Account kinds. A person's exact role name is user.role_label. */
export const ROLE_LABEL: Record<Role, string> = {
  ADMIN: t('Admin'),
  AGENT: t('Staff'),
  CUSTOMER: t('Requester'),
}

/** Areas and actions of the rights table (app/services/permissions.py). */
export type Module = 'tickets' | 'internal_notes' | 'organisation' | 'users' | 'roles' | 'settings' | 'ticket_setup'
export type Action = 'read' | 'create' | 'update' | 'delete'

/** True when this person's role gives them the right. The API checks again. */
export function can(user: CurrentUser, module: Module, action: Action): boolean {
  return user.permissions[module]?.includes(action) ?? false
}

/** Every page that has its own menu entry. */
export type AppPath =
  | '/'
  | '/tickets'
  | '/organisation/departments'
  | '/organisation/locations'
  | '/organisation/teams'
  | '/settings/users'
  | '/settings/roles'
  | '/settings/ticket-rules'
  | '/settings/saved-replies'
  | '/settings/categories'
  | '/settings/services'
  | '/settings/issue-types'
  | '/settings/priority-matrix'
  | '/settings/tags'
  | '/help'

export type NavLink = {
  to: AppPath
  label: string
  icon: LucideIcon
  /** The right needed to open the page. None: everyone who is signed in. */
  need?: readonly [Module, Action]
}

/** A menu section that opens and closes, with its pages underneath. */
export type NavGroup = {
  id: string
  label: string
  icon: LucideIcon
  children: readonly NavLink[]
}

export type NavEntry = NavLink | NavGroup

/** A labelled block of the menu, e.g. Workspace or Administration. */
export type NavSection = {
  id: string
  label: string
  entries: readonly NavEntry[]
}

export function isNavGroup(entry: NavEntry): entry is NavGroup {
  return 'children' in entry
}

/**
 * The left menu, in labelled sections. A page's own guard uses the same
 * rights (see canSee). New pages go inside the section they belong to.
 */
export const NAV: readonly NavSection[] = [
  {
    id: 'workspace',
    label: t('Workspace'),
    entries: [
      { to: '/', label: t('Dashboard'), icon: LayoutDashboard },
      { to: '/tickets', label: t('Tickets'), icon: Ticket, need: ['tickets', 'read'] },
      {
        id: 'organisation',
        label: t('Organisation'),
        icon: Building2,
        children: [
          { to: '/organisation/teams', label: t('Teams'), icon: Network, need: ['organisation', 'read'] },
          { to: '/organisation/departments', label: t('Departments'), icon: Building2, need: ['organisation', 'read'] },
          { to: '/organisation/locations', label: t('Locations'), icon: MapPin, need: ['organisation', 'read'] },
        ],
      },
      { to: '/help', label: t('Help & guide'), icon: LifeBuoy },
    ],
  },
  {
    id: 'admin',
    label: t('Administration'),
    entries: [
      {
        id: 'access',
        label: t('Users & access'),
        icon: ShieldCheck,
        children: [
          { to: '/settings/users', label: t('Users'), icon: Users, need: ['users', 'read'] },
          { to: '/settings/roles', label: t('Roles & permissions'), icon: KeyRound, need: ['roles', 'read'] },
        ],
      },
      {
        id: 'settings',
        label: t('Settings'),
        icon: Settings,
        children: [
          { to: '/settings/ticket-rules', label: t('Ticket rules'), icon: Timer, need: ['settings', 'read'] },
          // Staff only: customers never have the right to edit tickets.
          { to: '/settings/saved-replies', label: t('Saved replies'), icon: MessageSquareText, need: ['tickets', 'update'] },
        ],
      },
      {
        id: 'ticket-setup',
        label: t('Ticket setup'),
        icon: ListChecks,
        children: [
          { to: '/settings/categories', label: t('Categories'), icon: FolderTree, need: ['ticket_setup', 'read'] },
          { to: '/settings/services', label: t('Services'), icon: Layers, need: ['ticket_setup', 'read'] },
          { to: '/settings/issue-types', label: t('Issue types'), icon: CircleAlert, need: ['ticket_setup', 'read'] },
          { to: '/settings/priority-matrix', label: t('Priority matrix'), icon: Grid3x3, need: ['settings', 'read'] },
          { to: '/settings/tags', label: t('Tags'), icon: Tags, need: ['ticket_setup', 'read'] },
        ],
      },
    ],
  },
]

function allowed(user: CurrentUser, link: NavLink): boolean {
  return link.need === undefined || can(user, ...link.need)
}

/** Every page in the menu, in menu order. */
export const NAV_LINKS: readonly NavLink[] = NAV.flatMap((section) =>
  section.entries.flatMap((entry) => (isNavGroup(entry) ? entry.children : [entry])),
)

/** The menu as this user sees it: only pages they may open, and sections and groups that still have one. */
export function navFor(user: CurrentUser): NavSection[] {
  return NAV.flatMap((section): NavSection[] => {
    const entries = section.entries.flatMap((entry): NavEntry[] => {
      if (!isNavGroup(entry)) return allowed(user, entry) ? [entry] : []
      const children = entry.children.filter((child) => allowed(user, child))
      return children.length > 0 ? [{ ...entry, children }] : []
    })
    return entries.length > 0 ? [{ ...section, entries }] : []
  })
}

export function canSee(user: CurrentUser, to: AppPath): boolean {
  const link = NAV_LINKS.find((l) => l.to === to)
  return link !== undefined && allowed(user, link)
}

/** True when this menu link is the current page or one of its detail pages. */
export function isActivePath(pathname: string, to: AppPath): boolean {
  return to === '/' ? pathname === '/' : pathname === to || pathname.startsWith(`${to}/`)
}

/** Where the current page sits in the menu, for the top bar: group (if any) and page. */
export function navTrail(pathname: string): { section?: string; page: string } | null {
  for (const entry of NAV.flatMap((section) => section.entries)) {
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
