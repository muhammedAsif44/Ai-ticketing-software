import { useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { TicketList } from '@/components/ticket-list'
import { listTicketsOptions } from '@/lib/api/gen/@tanstack/react-query.gen'
import { guardPage } from '@/lib/guards'

export const Route = createFileRoute('/_app/tickets')({
  beforeLoad: guardPage('/tickets'),
  component: TicketsPage,
})

function TicketsPage() {
  const { user } = Route.useRouteContext()
  const tickets = useQuery(listTicketsOptions())

  return (
    <>
      <PageHeader
        title={user.role === 'CUSTOMER' ? 'My tickets' : 'Tickets'}
        description={
          user.role === 'CUSTOMER'
            ? 'Tickets from your company.'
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
        <TicketList tickets={tickets.data} label="Tickets" />
      )}
    </>
  )
}
