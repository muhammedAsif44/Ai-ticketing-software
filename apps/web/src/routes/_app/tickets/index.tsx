import { useQuery } from '@tanstack/react-query'
import { createFileRoute, Link } from '@tanstack/react-router'
import { Plus } from 'lucide-react'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { TicketList } from '@/components/ticket-list'
import { buttonVariants } from '@/components/ui/button'
import { errorMessage } from '@/lib/api/client'
import { listTicketsOptions } from '@/lib/api/gen/@tanstack/react-query.gen'
import { can } from '@/lib/auth'
import { guardPage } from '@/lib/guards'

export const Route = createFileRoute('/_app/tickets/')({
  beforeLoad: guardPage('/tickets'),
  component: TicketsPage,
})

function TicketsPage() {
  const { user } = Route.useRouteContext()
  const tickets = useQuery(listTicketsOptions())
  const canRaise = can(user, 'tickets', 'create')

  return (
    <>
      <PageHeader
        title={user.role === 'CUSTOMER' ? 'My tickets' : 'Tickets'}
        description={
          user.role === 'CUSTOMER'
            ? 'Tickets from your company.'
            : user.ticket_scope === 'ALL'
              ? 'All tickets.'
              : 'Tickets in projects you work on.'
        }
        actions={
          canRaise && (
            <Link to="/tickets/new" className={buttonVariants()}>
              <Plus aria-hidden />
              New ticket
            </Link>
          )
        }
      />
      {tickets.isPending ? (
        <ListSkeleton />
      ) : tickets.isError ? (
        <ErrorState message={errorMessage(tickets.error)} onRetry={() => void tickets.refetch()} />
      ) : tickets.data.length === 0 ? (
        <EmptyState
          title="No tickets yet"
          description={canRaise ? 'Use New ticket to raise the first one.' : 'New tickets will show up here.'}
        />
      ) : (
        <TicketList tickets={tickets.data} label="Tickets" />
      )}
    </>
  )
}
