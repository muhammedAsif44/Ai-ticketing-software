import { t } from '@/lib/i18n'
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
  getTicketOptionsOptions,
  listStaffOptions,
  listTicketsOptions,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { can } from '@/lib/auth'
import { filterItems } from '@/lib/catalogue'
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
import { CUSTOMER_STATUS_LABEL, LEVEL_LABEL, PRIORITY_ITEMS, REQUEST_TYPE_LABEL, STATUS_LABEL } from '@/lib/tickets'
import { cn } from '@/lib/utils'

export const Route = createFileRoute('/_app/tickets/')({
  validateSearch: ticketSearchSchema,
  beforeLoad: guardPage('/tickets'),
  component: TicketsPage,
})

const ANY = 'any'
const withAny = (label: string, items: Record<string, string>) => ({ [ANY]: label, ...items })
const STATUS_ITEMS = withAny(t('Any status'), STATUS_LABEL)
const CUSTOMER_STATUS_ITEMS = withAny(t('Any status'), CUSTOMER_STATUS_LABEL)
const ANY_PRIORITY_ITEMS = withAny(t('Any priority'), PRIORITY_ITEMS)
const REQUEST_TYPE_ITEMS = withAny(t('Any request type'), REQUEST_TYPE_LABEL)
const IMPACT_ITEMS = withAny(t('Any impact'), LEVEL_LABEL)
const URGENCY_ITEMS = withAny(t('Any urgency'), LEVEL_LABEL)
/** Choice of the category filter for tickets that have none. */
const UNCATEGORISED = 'uncategorised'
/** Filters staff open with More filters. */
const MORE_FILTERS = ['department_id', 'service_id', 'issue_type_id', 'impact', 'urgency', 'tag'] as const

function TicketsPage() {
  const { user } = Route.useRouteContext()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const staff = user.role !== 'CUSTOMER'
  const tickets = useQuery({ ...listTicketsOptions({ query: ticketQuery(search) }), placeholderData: keepPreviousData })
  const organisation = useQuery({ ...getOrganisationOptionsOptions(), enabled: staff })
  const choices = useQuery(getTicketOptionsOptions())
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
  const { page: _page, view: _view, search: _text, sort: _sort, ...filters } = search
  const activeFilters = Object.values(filters).filter(Boolean).length
  const moreActive = MORE_FILTERS.filter((name) => search[name]).length
  const [moreOpen, setMoreOpen] = useState(moreActive > 0)

  const views: [TicketView, string][] = staff
    ? [['all', t('All')], ['open', t('Open')], ['mine', t('My tickets')], ['unassigned', t('Unassigned')], ['overdue', t('Overdue')]]
    : [['all', t('All')], ['open', t('Open')], ['mine', t('Raised by me')], ['overdue', t('Overdue')]]
  const current = search.view ?? 'all'
  const count: Partial<Record<TicketView, number>> = counts.data
    ? { open: counts.data.open, mine: counts.data.mine, unassigned: counts.data.unassigned, overdue: counts.data.overdue }
    : {}
  const viewHint: Record<TicketView, string> = {
    all: t('Every ticket you can see, open or closed.'),
    open: t('Tickets that are not resolved or closed yet.'),
    mine: staff ? t('Open tickets you own or help on.') : t('Open tickets you raised.'),
    unassigned: t('Open tickets with no owner yet. Pick one up.'),
    overdue: t('Open tickets past their due time. Handle these first.'),
  }
  const teamItems = optionItems(organisation.data?.teams, t('Any team'))
  const departmentItems = optionItems(organisation.data?.departments, t('Any department'))
  const { [NONE]: anyCategory, ...categories } = filterItems(choices.data?.categories, t('Any category'))
  const categoryItems = {
    [NONE]: anyCategory,
    ...(staff && { [UNCATEGORISED]: t('Not categorised') }),
    ...categories,
  }
  const category = choices.data?.categories.find((c) => c.id === search.category_id)
  const pickId = (value: string) => (value === NONE ? undefined : value)
  const ownerItems = withAny(t('Any owner'), Object.fromEntries((people.data ?? []).map((p) => [p.id, p.full_name])))

  return (
    <>
      <PageHeader
        title={staff ? t('Tickets') : t('My tickets')}
        description={
          !staff
            ? t('Tickets you raised.')
            : user.ticket_scope === 'ALL'
              ? t('All tickets.')
              : t("Your teams' tickets.")
        }
        actions={
          canRaise && (
            <Link to="/tickets/new" className={buttonVariants()}>
              <Plus aria-hidden />{t('New ticket')}</Link>
          )
        }
      />
      <div className="flex flex-col gap-1.5">
        <nav aria-label={t('Ticket views')} className="-mx-1 flex gap-1 overflow-x-auto px-1 pb-1">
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
                    'ms-1.5 rounded-full px-1.5 text-xs tabular-nums',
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
          <SearchInput value={search.search ?? ''} onChange={onText} label={t('Search by number or words')} />
          <Button
            variant="outline"
            className="h-auto shrink-0 self-stretch sm:hidden"
            aria-expanded={filtersOpen}
            aria-controls="ticket-filters"
            onClick={() => setFiltersOpen((open) => !open)}
          >
            <SlidersHorizontal aria-hidden />{t('Filters')}{activeFilters > 0 && (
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
          <FilterSelect label={t('Status')} items={staff ? STATUS_ITEMS : CUSTOMER_STATUS_ITEMS} value={search.status ?? ANY} onChange={(v) => setSearch({ status: pick(v) as TicketSearch['status'] })} />
          <FilterSelect label={t('Priority')} items={ANY_PRIORITY_ITEMS} value={search.priority ?? ANY} onChange={(v) => setSearch({ priority: pick(v) as TicketSearch['priority'] })} />
          <FilterSelect label={t('Request type')} items={REQUEST_TYPE_ITEMS} value={search.request_type ?? ANY} onChange={(v) => setSearch({ request_type: pick(v) as TicketSearch['request_type'] })} />
          <FilterSelect
            label={t('Category')}
            items={categoryItems}
            value={search.uncategorised ? UNCATEGORISED : (search.category_id ?? NONE)}
            onChange={(v) =>
              setSearch({
                uncategorised: v === UNCATEGORISED || undefined,
                category_id: v === UNCATEGORISED ? undefined : pickId(v),
                subcategory_id: undefined,
              })
            }
          />
          {category && category.subcategories.length > 0 && (
            <FilterSelect label={t('Subcategory')} items={filterItems(category.subcategories, t('Any subcategory'))} value={search.subcategory_id ?? NONE} onChange={(v) => setSearch({ subcategory_id: pickId(v) })} />
          )}
          {staff && (
            <FilterSelect label={t('Team')} items={teamItems} value={search.team_id ?? NONE} onChange={(v) => setSearch({ team_id: pickId(v) })} />
          )}
          {staff && (
            <FilterSelect label={t('Owner')} items={ownerItems} value={search.owner_id ?? ANY} onChange={(v) => setSearch({ owner_id: pick(v) })} />
          )}
          <FilterSelect label={t('Sort')} className="sm:w-44" items={SORT_LABEL} value={search.sort ?? '-updated'} onChange={(v) => setSearch({ sort: v as TicketSearch['sort'] })} />
          {staff && (
            <Button
              variant="outline"
              className="col-span-2 sm:col-span-1"
              aria-expanded={moreOpen}
              onClick={() => setMoreOpen((open) => !open)}
            >
              {moreOpen ? t('Fewer filters') : t('More filters')}
              {!moreOpen && moreActive > 0 && ` (${moreActive})`}
            </Button>
          )}
          {staff && moreOpen && (
            <>
              <FilterSelect label={t('Service')} items={filterItems(choices.data?.services, t('Any service'))} value={search.service_id ?? NONE} onChange={(v) => setSearch({ service_id: pickId(v) })} />
              <FilterSelect label={t('Issue type')} items={filterItems(choices.data?.issue_types, t('Any issue type'))} value={search.issue_type_id ?? NONE} onChange={(v) => setSearch({ issue_type_id: pickId(v) })} />
              <FilterSelect label={t('Impact')} items={IMPACT_ITEMS} value={search.impact ?? ANY} onChange={(v) => setSearch({ impact: pick(v) as TicketSearch['impact'] })} />
              <FilterSelect label={t('Urgency')} items={URGENCY_ITEMS} value={search.urgency ?? ANY} onChange={(v) => setSearch({ urgency: pick(v) as TicketSearch['urgency'] })} />
              <FilterSelect label={t('Department')} items={departmentItems} value={search.department_id ?? NONE} onChange={(v) => setSearch({ department_id: pickId(v) })} />
              <div className="sm:w-40">
                <SearchInput value={search.tag ?? ''} onChange={onTag} label={t('Tag')} />
              </div>
            </>
          )}
          {hasFilters(search) && (
            <Button
              variant="ghost"
              className="col-span-2 sm:col-span-1"
              onClick={() => void navigate({ search: { view: search.view }, replace: true })}
            >
              <X aria-hidden />{t('Clear filters')}</Button>
          )}
        </div>
      </div>
      {tickets.isPending ? (
        <ListSkeleton />
      ) : tickets.isError ? (
        <ErrorState message={errorMessage(tickets.error)} onRetry={() => void tickets.refetch()} />
      ) : tickets.data.items.length === 0 ? (
        <EmptyState
          title={hasFilters(search) || current !== 'all' ? t('No tickets match') : t('No tickets yet')}
          description={
            hasFilters(search) || current !== 'all'
              ? t('Try other filters, or clear them.')
              : canRaise
                ? t('Use New ticket to raise the first one.')
                : t('New tickets will show up here.')
          }
        />
      ) : (
        <div className={cn('space-y-3 transition-opacity', tickets.isPlaceholderData && 'opacity-60')} aria-busy={tickets.isFetching}>
          <p className="text-sm text-muted-foreground tabular-nums" role="status">
            {t('{{count}} tickets', { count: tickets.data.total })}
          </p>
          <TicketList tickets={tickets.data.items} label={t('Tickets')} showRequester={staff} forRequester={!staff} />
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
