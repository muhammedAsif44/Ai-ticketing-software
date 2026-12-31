import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { Plus, SlidersHorizontal, X } from 'lucide-react'
import { useCallback, useState } from 'react'
import { FilterSelect, SearchInput } from '@/components/list-toolbar'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { PaginationBar } from '@/components/pagination-bar'
import { TicketList } from '@/components/ticket-list'
import { Button, buttonVariants } from '@/components/ui/button'
import { errorMessage } from '@/lib/api/client'
import {
  getDashboardOptions,
  getOrganisationOptionsOptions,
  listStaffOptions,
  listTicketsOptions,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { can } from '@/lib/auth'
import { guardPage } from '@/lib/guards'
import { NONE, optionItems } from '@/lib/organisation'
import {
  hasFilters,
  SORT_LABEL,
  TICKET_PAGE_SIZE,
  ticketQuery,
  type TicketSearch,
  ticketSearchSchema,
  type TicketView,
} from '@/lib/ticket-search'
import { CUSTOMER_STATUS_LABEL, PRIORITIES, PRIORITY_LABEL, STATUS_LABEL, TYPE_LABEL } from '@/lib/tickets'
import { cn } from '@/lib/utils'

export const Route = createFileRoute('/_app/tickets/')({
  validateSearch: ticketSearchSchema,
  beforeLoad: guardPage('/tickets'),
  component: TicketsPage,
})

const ANY = 'any'
const withAny = (label: string, items: Record<string, string>) => ({ [ANY]: label, ...items })
const STATUS_ITEMS = withAny('Any status', STATUS_LABEL)
const CUSTOMER_STATUS_ITEMS = withAny('Any status', CUSTOMER_STATUS_LABEL)
const PRIORITY_ITEMS = withAny('Any priority', Object.fromEntries(PRIORITIES.map((p) => [p, PRIORITY_LABEL[p]])))
const TYPE_ITEMS = withAny('Any type', TYPE_LABEL)

function TicketsPage() {
  const { user } = Route.useRouteContext()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const staff = user.role !== 'CUSTOMER'
  const tickets = useQuery({ ...listTicketsOptions({ query: ticketQuery(search) }), placeholderData: keepPreviousData })
  const organisation = useQuery({ ...getOrganisationOptionsOptions(), enabled: staff })
  const people = useQuery({ ...listStaffOptions(), enabled: staff })
  const counts = useQuery(getDashboardOptions())
  const canRaise = can(user, 'tickets', 'create')

  const setSearch = useCallback(
    (next: Partial<TicketSearch>) =>
      void navigate({ search: (prev) => ({ ...prev, page: undefined, ...next }), replace: true }),
    [navigate],
  )
  const onText = useCallback((text: string) => setSearch({ search: text || undefined }), [setSearch])
  const onTag = useCallback((text: string) => setSearch({ tag: text || undefined }), [setSearch])
  const pick = (value: string) => (value === ANY ? undefined : value)
  // Phones: filters fold away behind a button so the list starts higher up.
  const [filtersOpen, setFiltersOpen] = useState(false)
  const activeFilters = [search.status, search.priority, search.type, search.team_id, search.department_id, search.owner_id, search.tag].filter(Boolean).length

  const views: [TicketView, string][] = staff
    ? [['all', 'All'], ['open', 'Open'], ['mine', 'My tickets'], ['unassigned', 'Unassigned'], ['overdue', 'Overdue']]
    : [['all', 'All'], ['open', 'Open'], ['mine', 'Raised by me'], ['overdue', 'Overdue']]
  const current = search.view ?? 'all'
  const count: Partial<Record<TicketView, number>> = counts.data
    ? { open: counts.data.open, mine: counts.data.mine, unassigned: counts.data.unassigned, overdue: counts.data.overdue }
    : {}
  const viewHint: Record<TicketView, string> = {
    all: 'Every ticket you can see, open or closed.',
    open: 'Tickets that are not resolved or closed yet.',
    mine: staff ? 'Open tickets you own or help on.' : 'Open tickets you raised.',
    unassigned: 'Open tickets with no owner yet. Pick one up.',
    overdue: 'Open tickets past their due time. Handle these first.',
  }
  const teamItems = optionItems(organisation.data?.teams, 'Any team')
  const departmentItems = optionItems(organisation.data?.departments, 'Any department')
  const pickId = (value: string) => (value === NONE ? undefined : value)
  const ownerItems = withAny('Any owner', Object.fromEntries((people.data ?? []).map((p) => [p.id, p.full_name])))

  return (
    <>
      <PageHeader
        title={staff ? 'Tickets' : 'My tickets'}
        description={
          !staff
            ? 'Tickets you raised.'
            : user.ticket_scope === 'ALL'
              ? 'All tickets.'
              : "Your teams' tickets."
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
      <div className="flex flex-col gap-1.5">
        <nav aria-label="Ticket views" className="-mx-1 flex gap-1 overflow-x-auto px-1 pb-1">
          {views.map(([view, label]) => (
            <Link
              key={view}
              from={Route.fullPath}
              to="/tickets"
              search={(prev) => ({ ...prev, page: undefined, view: view === 'all' ? undefined : view })}
              aria-current={current === view ? 'page' : undefined}
              className={cn(
                'inline-flex h-9 shrink-0 items-center rounded-lg px-3 text-sm font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring',
                current === view ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-muted hover:text-foreground',
              )}
            >
              {label}
              {count[view] !== undefined && (
                <span
                  className={cn(
                    'ml-1.5 rounded-full px-1.5 text-xs tabular-nums',
                    current === view ? 'bg-primary-foreground/20' : 'bg-muted text-foreground',
                    view === 'overdue' && count[view] > 0 && current !== view && 'bg-destructive/10 text-destructive',
                  )}
                >
                  {count[view]}
                </span>
              )}
            </Link>
          ))}
        </nav>
        <p className="text-sm text-muted-foreground">{viewHint[current]}</p>
      </div>
      {/* Desktop: search and filters share one row that wraps. Phones: search plus a Filters button. */}
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
        <div className="flex gap-2 sm:contents">
          <SearchInput value={search.search ?? ''} onChange={onText} label="Search by number or words" />
          <Button
            variant="outline"
            className="h-auto shrink-0 self-stretch sm:hidden"
            aria-expanded={filtersOpen}
            aria-controls="ticket-filters"
            onClick={() => setFiltersOpen((open) => !open)}
          >
            <SlidersHorizontal aria-hidden />
            Filters
            {activeFilters > 0 && (
              <span className="rounded-full bg-primary px-1.5 text-xs leading-5 text-primary-foreground tabular-nums">
                {activeFilters}
              </span>
            )}
          </Button>
        </div>
        <div
          id="ticket-filters"
          className={cn('grid grid-cols-2 gap-2 sm:contents', !filtersOpen && 'max-sm:hidden')}
        >
          <FilterSelect label="Status" items={staff ? STATUS_ITEMS : CUSTOMER_STATUS_ITEMS} value={search.status ?? ANY} onChange={(v) => setSearch({ status: pick(v) as TicketSearch['status'] })} />
          <FilterSelect label="Priority" items={PRIORITY_ITEMS} value={search.priority ?? ANY} onChange={(v) => setSearch({ priority: pick(v) as TicketSearch['priority'] })} />
          <FilterSelect label="Type" items={TYPE_ITEMS} value={search.type ?? ANY} onChange={(v) => setSearch({ type: pick(v) as TicketSearch['type'] })} />
          {staff && (
            <>
              <FilterSelect label="Team" items={teamItems} value={search.team_id ?? NONE} onChange={(v) => setSearch({ team_id: pickId(v) })} />
              <FilterSelect label="Department" items={departmentItems} value={search.department_id ?? NONE} onChange={(v) => setSearch({ department_id: pickId(v) })} />
            </>
          )}
          {staff && (
            <FilterSelect label="Owner" items={ownerItems} value={search.owner_id ?? ANY} onChange={(v) => setSearch({ owner_id: pick(v) })} />
          )}
          <FilterSelect label="Sort" className="sm:w-44" items={SORT_LABEL} value={search.sort ?? '-updated'} onChange={(v) => setSearch({ sort: v as TicketSearch['sort'] })} />
          {staff && (
            <div className="col-span-2 sm:w-40">
              <SearchInput value={search.tag ?? ''} onChange={onTag} label="Tag" />
            </div>
          )}
          {hasFilters(search) && (
            <Button
              variant="ghost"
              className="col-span-2 sm:col-span-1"
              onClick={() => void navigate({ search: { view: search.view }, replace: true })}
            >
              <X aria-hidden />
              Clear filters
            </Button>
          )}
        </div>
      </div>
      {tickets.isPending ? (
        <ListSkeleton />
      ) : tickets.isError ? (
        <ErrorState message={errorMessage(tickets.error)} onRetry={() => void tickets.refetch()} />
      ) : tickets.data.items.length === 0 ? (
        <EmptyState
          title={hasFilters(search) || current !== 'all' ? 'No tickets match' : 'No tickets yet'}
          description={
            hasFilters(search) || current !== 'all'
              ? 'Try other filters, or clear them.'
              : canRaise
                ? 'Use New ticket to raise the first one.'
                : 'New tickets will show up here.'
          }
        />
      ) : (
        <div className={cn('space-y-3 transition-opacity', tickets.isPlaceholderData && 'opacity-60')} aria-busy={tickets.isFetching}>
          <p className="text-sm text-muted-foreground tabular-nums" role="status">
            {tickets.data.total.toLocaleString()} {tickets.data.total === 1 ? 'ticket' : 'tickets'}
          </p>
          <TicketList tickets={tickets.data.items} label="Tickets" showRequester={staff} forRequester={!staff} />
          <PaginationBar
            page={tickets.data.page}
            pageSize={TICKET_PAGE_SIZE}
            total={tickets.data.total}
            onPage={(page) => void navigate({ search: (prev) => ({ ...prev, page }) })}
          />
        </div>
      )}
    </>
  )
}
