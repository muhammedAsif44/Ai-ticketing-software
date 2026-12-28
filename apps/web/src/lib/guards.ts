import { redirect } from '@tanstack/react-router'
import type { CurrentUser } from './api/auth'
import { canSee, type NavItem } from './auth'

/**
 * Use in a page's beforeLoad: a user whose role may not open the page goes
 * to /forbidden. The API checks again on every request; this only keeps
 * people out of pages that would fail anyway.
 */
export function guardPage(to: NavItem['to']) {
  return ({ context }: { context: { user: CurrentUser } }) => {
    if (!canSee(context.user, to)) {
      throw redirect({ to: '/forbidden' })
    }
  }
}
