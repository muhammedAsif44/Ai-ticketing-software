import { Link } from '@tanstack/react-router'
import { OverdueBadge, PriorityBadge, StatusBadge } from '@/components/badges'
import type { TicketSummary } from '@/lib/api/gen'
import { isOverdue } from '@/lib/tickets'

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

/** One row per ticket: number and title on the left, priority, status and date on the right. */
export function TicketList({ tickets, label }: { tickets: TicketSummary[]; label: string }) {
  return (
    <ul className="divide-y overflow-hidden rounded-xl border bg-card" aria-label={label}>
      {tickets.map((t) => (
        <li key={t.id}>
          <Link
            to="/tickets/$ticketId"
            params={{ ticketId: t.id }}
            className="flex flex-col gap-2 px-4 py-3.5 transition-colors outline-none hover:bg-muted/50 focus-visible:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset sm:flex-row sm:items-center sm:gap-4"
          >
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-muted-foreground tabular-nums">{t.number}</p>
              <p className="truncate font-medium">{t.title}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2 sm:justify-end">
              {isOverdue(t) && <OverdueBadge />}
              <PriorityBadge priority={t.priority} />
              <StatusBadge status={t.status} />
              <time
                dateTime={t.created_at}
                className="text-xs text-muted-foreground tabular-nums sm:w-24 sm:text-right"
              >
                {dateFormat.format(new Date(t.created_at))}
              </time>
            </div>
          </Link>
        </li>
      ))}
    </ul>
  )
}
