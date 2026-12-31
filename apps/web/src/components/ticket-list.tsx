import { Link } from '@tanstack/react-router'
import { OverdueBadge, PriorityBadge, StatusBadge } from '@/components/badges'
import type { TicketListItem } from '@/lib/api/gen'

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

/** One row per ticket: number, title, team and owner on the left; badges on the right. */
export function TicketList({
  tickets,
  label,
  showRequester = true,
  forRequester = false,
}: {
  tickets: TicketListItem[]
  label: string
  showRequester?: boolean
  /** The viewer is a requester: plain status names. */
  forRequester?: boolean
}) {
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
              <p className="truncate text-xs font-medium text-muted-foreground tabular-nums">
                {[t.number, showRequester && t.requester_name, t.team_name ?? t.department_name]
                  .filter(Boolean)
                  .join(' · ')}
              </p>
              <p className="truncate font-medium">{t.title}</p>
              <p className="truncate text-xs text-muted-foreground">
                {t.owner ? `Owner: ${t.owner.full_name}` : 'No owner yet'}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 sm:justify-end">
              {t.is_overdue && <OverdueBadge />}
              <PriorityBadge priority={t.priority} />
              <StatusBadge status={t.status} customer={forRequester} />
              <time
                dateTime={t.updated_at}
                title={`Updated ${dateFormat.format(new Date(t.updated_at))}`}
                className="text-xs text-muted-foreground tabular-nums sm:w-24 sm:text-right"
              >
                {dateFormat.format(new Date(t.updated_at))}
              </time>
            </div>
          </Link>
        </li>
      ))}
    </ul>
  )
}
