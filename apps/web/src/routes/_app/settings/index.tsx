import { createFileRoute, redirect } from '@tanstack/react-router'
import { canSee, isNavGroup, NAV } from '@/lib/auth'

const SETTINGS_PAGES = NAV.flatMap((entry) =>
  isNavGroup(entry) && entry.id === 'settings' ? entry.children : [],
)

/**
 * /settings has no page of its own: open the first settings page this
 * person may see (Users, Roles, Ticket rules, in menu order).
 */
export const Route = createFileRoute('/_app/settings/')({
  beforeLoad: ({ context }) => {
    const first = SETTINGS_PAGES.find((page) => canSee(context.user, page.to))
    throw redirect({ to: first?.to ?? '/forbidden', replace: true })
  },
})
