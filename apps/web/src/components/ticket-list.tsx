import { t, locale } from '@/lib/i18n'
import { Link } from '@tanstack/react-router'
import { OverdueBadge, PriorityBadge, StatusBadge } from '@/components/badges'
import type { TicketListItem } from '@/lib/api/gen'
import { localName } from '@/lib/catalogue'

const dateFormat = new Intl.DateTimeFormat(locale, { dateStyle: 'medium' })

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
      {tickets.map((ticket) => (
        <li key={ticket.id}>
          <Link
            to="/tickets/$ticketId"
            params={{ ticketId: ticket.id }}
            className="flex flex-col gap-2 px-4 py-3.5 transition-colors outline-none hover:bg-muted/50 focus-visible:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset sm:flex-row sm:items-center sm:gap-4"
          >
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-medium text-muted-foreground tabular-nums">
                {[ticket.number, showRequester && ticket.requester_name, ticket.team_name ?? ticket.department_name]
                  .filter(Boolean)
                  .join(' · ')}
              </p>
              <p className="truncate font-medium"><bdi>{ticket.title}</bdi></p>
              <p className="truncate text-xs text-muted-foreground">
                {[
                  ticket.owner ? t('Owner: {{name}}', { name: ticket.owner.full_name }) : t('No owner yet'),
                  ticket.category ? localName(ticket.category) : !forRequester && t('Not categorised'),
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 sm:justify-end">
              {ticket.is_overdue && <OverdueBadge />}
              <PriorityBadge priority={ticket.priority} />
              <StatusBadge status={ticket.status} customer={forRequester} />
              <time
                dateTime={ticket.updated_at}
                title={t('Updated {{date}}', { date: dateFormat.format(new Date(ticket.updated_at)) })}
                className="text-xs text-muted-foreground tabular-nums sm:w-24 sm:text-end"
              >
                {dateFormat.format(new Date(ticket.updated_at))}
              </time>
            </div>
          </Link>
        </li>
      ))}
    </ul>
  )
}
