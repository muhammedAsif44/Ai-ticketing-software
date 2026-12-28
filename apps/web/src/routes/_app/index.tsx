import { useQuery } from '@tanstack/react-query'
import { createFileRoute, Link } from '@tanstack/react-router'
import { CheckCircle2, CircleDot, Clock, Inbox, type LucideIcon } from 'lucide-react'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { TicketList } from '@/components/ticket-list'
import { Skeleton } from '@/components/ui/skeleton'
import type { TicketSummary } from '@/lib/api/gen'
import { listTicketsOptions } from '@/lib/api/gen/@tanstack/react-query.gen'
import { isOpen, isOverdue } from '@/lib/tickets'
import { cn } from '@/lib/utils'

export const Route = createFileRoute('/_app/')({ component: DashboardPage })

type Stat = {
  label: string
  hint: string
  icon: LucideIcon
  tone: string
  count: (tickets: TicketSummary[]) => number
}

const STATS: Stat[] = [
  {
    label: 'Open',
    hint: 'Not resolved or closed yet',
    icon: Inbox,
    tone: 'bg-primary/10 text-primary',
    count: (all) => all.filter(isOpen).length,
  },
  {
    label: 'New',
    hint: 'Waiting for an owner',
    icon: CircleDot,
    tone: 'bg-sky-500/10 text-sky-700 dark:text-sky-300',
    count: (all) => all.filter((t) => t.status === 'NEW').length,
  },
  {
    label: 'Overdue',
    hint: 'Past the due date',
    icon: Clock,
    tone: 'bg-red-500/10 text-red-700 dark:text-red-400',
    count: (all) => all.filter(isOverdue).length,
  },
  {
    label: 'Done',
    hint: 'Resolved or closed',
    icon: CheckCircle2,
    tone: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300',
    count: (all) => all.filter((t) => !isOpen(t)).length,
  },
]

const LATEST_COUNT = 5

function DashboardPage() {
  const { user } = Route.useRouteContext()
  const tickets = useQuery(listTicketsOptions())

  const latest = tickets.data
    ? [...tickets.data]
        .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))
        .slice(0, LATEST_COUNT)
    : []

  return (
    <>
      <PageHeader
        title={`Welcome, ${user.full_name.split(' ')[0]}`}
        description={
          user.role === 'CUSTOMER'
            ? "Here is where your company's tickets stand today."
            : 'Here is where your tickets stand today.'
        }
      />
      {tickets.isError ? (
        <ErrorState message={tickets.error.message} onRetry={() => void tickets.refetch()} />
      ) : (
        <>
          <section aria-label="Ticket counts" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {STATS.map((stat) => (
              <div key={stat.label} className="rounded-xl border bg-card p-4">
                <div className="flex items-center gap-2">
                  <span
                    className={cn('flex size-7 items-center justify-center rounded-md', stat.tone)}
                  >
                    <stat.icon className="size-4" aria-hidden />
                  </span>
                  <span className="text-sm font-medium">{stat.label}</span>
                </div>
                {/* div, not p: the loading placeholder is a div, and a div inside a p is invalid HTML */}
                <div className="mt-3 text-3xl font-semibold tabular-nums">
                  {tickets.data ? stat.count(tickets.data) : <Skeleton className="h-9 w-12" />}
                </div>
                <p className="mt-1 text-xs text-muted-foreground">{stat.hint}</p>
              </div>
            ))}
          </section>

          <section aria-labelledby="latest-heading" className="space-y-3">
            <div className="flex items-baseline justify-between gap-4">
              <h2 id="latest-heading" className="text-base font-semibold">
                Latest tickets
              </h2>
              <Link
                to="/tickets"
                className="rounded-sm text-sm font-medium text-primary underline-offset-4 hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
              >
                View all tickets
              </Link>
            </div>
            {tickets.isPending ? (
              <ListSkeleton rows={3} />
            ) : latest.length === 0 ? (
              <EmptyState title="No tickets yet" description="New tickets will show up here." />
            ) : (
              <TicketList tickets={latest} label="Latest tickets" />
            )}
          </section>
        </>
      )}
    </>
  )
}
