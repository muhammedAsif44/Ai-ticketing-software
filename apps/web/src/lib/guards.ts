import { redirect } from '@tanstack/react-router'
import type { CurrentUser } from './api/gen'
import { type Action, type AppPath, can, canSee, type Module } from './auth'

type GuardOptions = { context: { user: CurrentUser } }

/**
 * Use in a page's beforeLoad: a user whose role may not open the page goes
 * to /forbidden. The API checks again on every request; this only keeps
 * people out of pages that would fail anyway.
 */
export function guardPage(to: AppPath) {
  return ({ context }: GuardOptions) => {
    if (!canSee(context.user, to)) {
      throw redirect({ to: '/forbidden' })
    }
  }
}

/** Same, for a page with no menu entry of its own, such as New ticket. */
export function guardRight(module: Module, action: Action) {
  return ({ context }: GuardOptions) => {
    if (!can(context.user, module, action)) {
      throw redirect({ to: '/forbidden' })
    }
  }
}
