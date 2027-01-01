import { t, locale } from '@/lib/i18n'
import { useQuery } from '@tanstack/react-query'
import { createFileRoute, Link } from '@tanstack/react-router'
import { CheckCircle2, Clock, Inbox, type LucideIcon, User, UserX } from 'lucide-react'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { TicketList } from '@/components/ticket-list'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api/client'
import type { TicketCounts } from '@/lib/api/gen'
import { getDashboardOptions, listTicketsOptions } from '@/lib/api/gen/@tanstack/react-query.gen'
import type { TicketSearch } from '@/lib/ticket-search'
import { cn } from '@/lib/utils'

export const Route = createFileRoute('/_app/')({ component: DashboardPage })

type Stat = {
  label: string
  hint: string
  icon: LucideIcon
  tone: string
  key: keyof TicketCounts
  /** The list that shows these tickets. */
  search: TicketSearch
}

const OPEN: Stat = {
  label: t('Open'),
  hint: t('Not resolved or closed yet'),
  icon: Inbox,
  tone: 'bg-primary/10 text-primary',
  key: 'open',
  search: { view: 'open' },
}
const OVERDUE: Stat = {
  label: t('Overdue'),
  hint: t('Open and past the due date'),
  icon: Clock,
  tone: 'bg-red-500/10 text-red-700 dark:text-red-400',
  key: 'overdue',
  search: { view: 'overdue', sort: 'due' },
}
const RESOLVED: Stat = {
  label: t('Resolved this week'),
  hint: t('Since Monday'),
  icon: CheckCircle2,
  tone: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300',
  key: 'resolved_this_week',
  search: { status: 'RESOLVED', sort: '-updated' },
}
const UNASSIGNED: Stat = {
  label: t('Unassigned'),
  hint: t('Open, waiting for an owner'),
  icon: UserX,
  tone: 'bg-sky-500/10 text-sky-700 dark:text-sky-300',
  key: 'unassigned',
  search: { view: 'unassigned' },
}
const RAISED: Stat = {
  label: t('Raised by me'),
  hint: t('Open tickets you raised'),
  icon: User,
  tone: 'bg-sky-500/10 text-sky-700 dark:text-sky-300',
  key: 'mine',
  search: { view: 'mine' },
}

function DashboardPage() {
  const { user } = Route.useRouteContext()
  const staff = user.role !== 'CUSTOMER'
  const counts = useQuery(getDashboardOptions())
  const latest = useQuery(listTicketsOptions({ query: { page_size: 5, sort: '-created' } }))
  const stats = [OPEN, staff ? UNASSIGNED : RAISED, OVERDUE, RESOLVED]

  return (
    <>
      <PageHeader
        title={t('Welcome, {{name}}', { name: user.full_name.split(' ')[0] })}
        description={
          staff ? t('Here is where your tickets stand today.') : t('Here is where your tickets stand today.')
        }
      />
      {counts.isError ? (
        <ErrorState message={errorMessage(counts.error)} onRetry={() => void counts.refetch()} />
      ) : (
        <section aria-label={t('Ticket counts')} className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {stats.map((stat) => (
            <Link
              key={stat.label}
              to="/tickets"
              search={stat.search}
              className="rounded-xl border bg-card p-4 transition-colors outline-none hover:border-primary/40 hover:bg-muted/30 focus-visible:ring-2 focus-visible:ring-ring"
            >
              <div className="flex items-center gap-2">
                <span className={cn('flex size-7 items-center justify-center rounded-md', stat.tone)}>
                  <stat.icon className="size-4" aria-hidden />
                </span>
                <span className="text-sm font-medium">{stat.label}</span>
              </div>
              {/* div, not p: the loading placeholder is a div, and a div inside a p is invalid HTML */}
              <div className="mt-3 text-3xl font-semibold tabular-nums">
                {counts.data ? counts.data[stat.key].toLocaleString(locale) : <Skeleton className="h-9 w-12" />}
              </div>
              <p className="mt-1 text-xs text-muted-foreground">{stat.hint}</p>
            </Link>
          ))}
        </section>
      )}
      <section aria-labelledby="latest-heading" className="space-y-3">
        <div className="flex items-baseline justify-between gap-4">
          <h2 id="latest-heading" className="text-base font-semibold">{t('Latest tickets')}</h2>
          <Link
            to="/tickets"
            className="rounded-sm text-sm font-medium text-primary underline-offset-4 hover:underline focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
          >{t('View all tickets')}</Link>
        </div>
        {latest.isPending ? (
          <ListSkeleton rows={3} />
        ) : latest.isError ? (
          <ErrorState message={errorMessage(latest.error)} onRetry={() => void latest.refetch()} />
        ) : latest.data.items.length === 0 ? (
          <EmptyState title={t('No tickets yet')} description={t('New tickets will show up here.')} />
        ) : (
          <TicketList tickets={latest.data.items} label={t('Latest tickets')} showRequester={staff} forRequester={!staff} />
        )}
      </section>
    </>
  )
}
