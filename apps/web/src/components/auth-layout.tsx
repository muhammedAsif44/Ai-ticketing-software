import { t } from '@/lib/i18n'
import type { ReactNode } from 'react'
import { PriorityBadge, StatusBadge } from '@/components/badges'
import { APP_NAME, Logo } from '@/components/brand'
import { LanguageSwitch } from '@/components/language-switch'
import type { TicketPriority, TicketStatus } from '@/lib/api/gen'

// Sample tickets drawn on the sign-in panel to show what the app is for.
// Decorative only: hidden from screen readers.
const SAMPLE_TICKETS: {
  number: string
  title: string
  status: TicketStatus
  priority: TicketPriority
}[] = [
  { number: 'IT-2026-2041', title: t('Checkout page shows error 500'), status: 'IN_PROGRESS', priority: 'HIGH' },
  { number: 'IT-2026-2040', title: t('Add export to CSV'), status: 'NEW', priority: 'LOW' },
  { number: 'IT-2026-2037', title: t('Reset email never arrives'), status: 'RESOLVED', priority: 'MEDIUM' },
]

/** Sign-in, password reset and invite pages: brand panel on wide screens, form on the right. */
export function AuthLayout({
  title,
  description,
  children,
  footer,
}: {
  title: string
  description?: string
  children: ReactNode
  footer?: ReactNode
}) {
  return (
    <div className="grid min-h-svh bg-background lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="hidden flex-col justify-between gap-10 bg-sidebar p-10 text-sidebar-foreground lg:flex xl:p-14">
        <div className="flex items-center gap-3 font-semibold">
          <Logo />
          {APP_NAME}
        </div>

        <div className="space-y-8">
          <div className="max-w-md space-y-3">
            <p className="text-3xl leading-tight font-semibold text-balance">{t('Every support request, tracked from first message to fix.')}</p>
            <p className="text-sm leading-relaxed">{t('People report issues, support teams pick them up, and everyone can see where each ticket stands.')}</p>
          </div>

          <ul className="max-w-md space-y-2.5" aria-hidden="true">
            {SAMPLE_TICKETS.map((sample, i) => (
              <li
                key={sample.number}
                className="rounded-xl bg-card p-4 text-card-foreground shadow-lg shadow-black/20"
                style={{ marginInlineStart: `${i * 1.25}rem` }}
              >
                <p className="text-xs font-medium text-muted-foreground tabular-nums">{sample.number}</p>
                <p className="truncate text-sm font-medium">{sample.title}</p>
                <div className="mt-2 flex items-center gap-2">
                  <PriorityBadge priority={sample.priority} />
                  <StatusBadge status={sample.status} />
                </div>
              </li>
            ))}
          </ul>
        </div>

        <p className="text-xs">{t("Need an account? Ask your company's admin to invite you.")}</p>
      </aside>

      <main className="relative flex flex-col items-center justify-center px-5 py-10 sm:px-8">
        <LanguageSwitch className="absolute top-3 end-3" />
        <div className="w-full max-w-sm">
          <div className="mb-10 flex items-center gap-2.5 font-semibold lg:hidden">
            <Logo />
            {APP_NAME}
          </div>
          <h1 className="text-2xl font-semibold">{title}</h1>
          {description && <p className="mt-1.5 text-sm text-muted-foreground">{description}</p>}
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-8 border-t pt-5 text-center text-sm">{footer}</div>}
        </div>
      </main>
    </div>
  )
}
