import type { ReactNode } from 'react'
import { PriorityBadge, StatusBadge } from '@/components/badges'
import { APP_NAME, BrandMark } from '@/components/brand'
import type { TicketPriority, TicketStatus } from '@/lib/api/gen'

// Sample tickets drawn on the sign-in panel to show what the app is for.
// Decorative only: hidden from screen readers.
const SAMPLE_TICKETS: {
  number: string
  title: string
  status: TicketStatus
  priority: TicketPriority
}[] = [
  { number: 'TKT-2041', title: 'Checkout page shows error 500', status: 'IN_PROGRESS', priority: 'HIGH' },
  { number: 'TKT-2040', title: 'Add export to CSV', status: 'NEW', priority: 'LOW' },
  { number: 'TKT-2037', title: 'Reset email never arrives', status: 'RESOLVED', priority: 'MEDIUM' },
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
        <div className="flex items-center gap-2.5 font-semibold text-white">
          <BrandMark />
          {APP_NAME}
        </div>

        <div className="space-y-8">
          <div className="max-w-md space-y-3">
            <p className="text-3xl leading-tight font-semibold text-balance text-white">
              Every customer request, tracked from first message to fix.
            </p>
            <p className="text-sm leading-relaxed">
              Customers report issues, your team picks them up, and everyone can see where each
              ticket stands.
            </p>
          </div>

          <ul className="max-w-md space-y-2.5" aria-hidden="true">
            {SAMPLE_TICKETS.map((t, i) => (
              <li
                key={t.number}
                className="rounded-xl bg-card p-4 text-card-foreground shadow-lg shadow-black/20"
                style={{ marginLeft: `${i * 1.25}rem` }}
              >
                <p className="text-xs font-medium text-muted-foreground tabular-nums">{t.number}</p>
                <p className="truncate text-sm font-medium">{t.title}</p>
                <div className="mt-2 flex items-center gap-2">
                  <PriorityBadge priority={t.priority} />
                  <StatusBadge status={t.status} />
                </div>
              </li>
            ))}
          </ul>
        </div>

        <p className="text-xs">Need an account? Ask your company's admin to invite you.</p>
      </aside>

      <main className="flex flex-col items-center justify-center px-5 py-10 sm:px-8">
        <div className="w-full max-w-sm">
          <div className="mb-10 flex items-center gap-2.5 font-semibold lg:hidden">
            <BrandMark />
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
