import { createFileRoute, redirect } from '@tanstack/react-router'
import { guardPage } from '@/lib/guards'

/**
 * /settings has no page of its own: open the first section.
 * Its sections (Users, and later Roles, Ticket rules, Saved replies) are in
 * the Settings part of the left menu.
 */
export const Route = createFileRoute('/_app/settings/')({
  beforeLoad: (options) => {
    guardPage('/settings/users')(options)
    throw redirect({ to: '/settings/users', replace: true })
  },
})
