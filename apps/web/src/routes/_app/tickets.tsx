import { useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { OverdueBadge, PriorityBadge, StatusBadge } from '@/components/badges'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import type { TicketSummary } from '@/lib/api/gen'
import { listTicketsOptions } from '@/lib/api/gen/@tanstack/react-query.gen'
import { guardPage } from '@/lib/guards'

export const Route = createFileRoute('/_app/tickets')({
  beforeLoad: guardPage('/tickets'),
  component: TicketsPage,
})

function isOverdue(t: TicketSummary): boolean {
  return (
    t.due_at !== null &&
    new Date(t.due_at) < new Date() &&
    t.status !== 'RESOLVED' &&
    t.status !== 'CLOSED'
  )
}

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

function TicketsPage() {
  const { user } = Route.useRouteContext()
  const tickets = useQuery(listTicketsOptions())

  return (
    <>
      <PageHeader
        title={user.role === 'CUSTOMER' ? 'My tickets' : 'Tickets'}
        description={
          user.role === 'CUSTOMER'
            ? "Tickets from your company."
            : user.role === 'AGENT'
              ? 'Tickets in projects you work on.'
              : 'All tickets.'
        }
      />
      {tickets.isPending ? (
        <ListSkeleton />
      ) : tickets.isError ? (
        <ErrorState message={tickets.error.message} onRetry={() => void tickets.refetch()} />
      ) : tickets.data.length === 0 ? (
        <EmptyState title="No tickets yet" description="New tickets will show up here." />
      ) : (
        <ul className="divide-y rounded-xl border" aria-label="Tickets">
          {tickets.data.map((t) => (
            <li key={t.id} className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:gap-4">
              <div className="min-w-0 flex-1">
                <p className="text-xs font-medium text-muted-foreground">{t.number}</p>
                <p className="truncate font-medium">{t.title}</p>
              </div>
              <div className="flex flex-wrap items-center gap-2 sm:justify-end">
                {isOverdue(t) && <OverdueBadge />}
                <PriorityBadge priority={t.priority} />
                <StatusBadge status={t.status} />
                <span className="text-xs text-muted-foreground">
                  {dateFormat.format(new Date(t.created_at))}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
