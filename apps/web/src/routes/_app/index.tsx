import { useQuery } from '@tanstack/react-query'
import { createFileRoute, Link } from '@tanstack/react-router'
import { ErrorState, PageHeader } from '@/components/page'
import { buttonVariants } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { listTicketsOptions } from '@/lib/api/gen/@tanstack/react-query.gen'

export const Route = createFileRoute('/_app/')({ component: DashboardPage })

function DashboardPage() {
  const { user } = Route.useRouteContext()
  const tickets = useQuery(listTicketsOptions())

  const counts = tickets.data
    ? {
        open: tickets.data.filter((t) => t.status !== 'RESOLVED' && t.status !== 'CLOSED').length,
        unassigned: tickets.data.filter((t) => t.status === 'NEW').length,
        resolved: tickets.data.filter((t) => t.status === 'RESOLVED' || t.status === 'CLOSED')
          .length,
      }
    : null

  return (
    <>
      <PageHeader
        title={`Welcome, ${user.full_name.split(' ')[0]}`}
        description="A quick look at your tickets. The full dashboard comes in a later step."
        actions={
          <Link to="/tickets" className={buttonVariants({ variant: 'outline' })}>
            View tickets
          </Link>
        }
      />
      {tickets.isError ? (
        <ErrorState message={tickets.error.message} onRetry={() => void tickets.refetch()} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-3">
          {(
            [
              ['Open', counts?.open, 'Not resolved or closed yet'],
              ['New', counts?.unassigned, 'Waiting for an owner'],
              ['Done', counts?.resolved, 'Resolved or closed'],
            ] as const
          ).map(([label, value, hint]) => (
            <Card key={label}>
              <CardHeader>
                <CardDescription>{label}</CardDescription>
                <CardTitle className="text-3xl tabular-nums">
                  {value === undefined ? <Skeleton className="h-9 w-12" /> : value}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">{hint}</CardContent>
            </Card>
          ))}
        </div>
      )}
    </>
  )
}
