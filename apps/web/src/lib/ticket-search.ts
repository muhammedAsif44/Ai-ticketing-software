import { t } from '@/lib/i18n'
import { z } from 'zod'
import type { ListTicketsData } from '@/lib/api/gen'

/**
 * Filters of the ticket list, kept in the URL: /tickets?view=mine&priority=HIGH.
 * Every field is optional. A bad value (a hand-edited URL) is dropped
 * instead of breaking the page.
 */
export const ticketSearchSchema = z.object({
  page: z.number().int().min(1).optional().catch(undefined),
  search: z.string().max(100).optional().catch(undefined),
  view: z.enum(['all', 'open', 'mine', 'unassigned', 'overdue']).optional().catch(undefined),
  status: z
    .enum(['NEW', 'ASSIGNED', 'IN_PROGRESS', 'WAITING_CUSTOMER', 'RESOLVED', 'CLOSED'])
    .optional()
    .catch(undefined),
  priority: z.enum(['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']).optional().catch(undefined),
  request_type: z.enum(['INCIDENT', 'SERVICE_REQUEST', 'QUESTION']).optional().catch(undefined),
  category_id: z.uuid().optional().catch(undefined),
  /** Staff: only tickets with no category. */
  uncategorised: z.literal(true).optional().catch(undefined),
  subcategory_id: z.uuid().optional().catch(undefined),
  service_id: z.uuid().optional().catch(undefined),
  issue_type_id: z.uuid().optional().catch(undefined),
  impact: z.enum(['HIGH', 'MEDIUM', 'LOW']).optional().catch(undefined),
  urgency: z.enum(['HIGH', 'MEDIUM', 'LOW']).optional().catch(undefined),
  team_id: z.uuid().optional().catch(undefined),
  department_id: z.uuid().optional().catch(undefined),
  owner_id: z.uuid().optional().catch(undefined),
  tag: z.string().max(50).optional().catch(undefined),
  sort: z.enum(['-updated', '-created', 'created', 'priority', 'due', '-number']).optional().catch(undefined),
})

export type TicketSearch = z.infer<typeof ticketSearchSchema>
export type TicketView = NonNullable<TicketSearch['view']>
export type TicketSort = NonNullable<TicketSearch['sort']>

export const TICKET_PAGE_SIZE = 25

export const SORT_LABEL: Record<TicketSort, string> = {
  '-updated': t('Recently updated'),
  '-created': t('Newest first'),
  created: t('Oldest first'),
  priority: t('Highest priority'),
  due: t('Due soonest'),
  '-number': t('Ticket number'),
}

/** The API query for these filters. */
export function ticketQuery(search: TicketSearch): NonNullable<ListTicketsData['query']> {
  return {
    page: search.page ?? 1,
    page_size: TICKET_PAGE_SIZE,
    search: search.search ?? '',
    view: search.view ?? 'all',
    status: search.status ? [search.status] : undefined,
    priority: search.priority ? [search.priority] : undefined,
    request_type: search.request_type ? [search.request_type] : undefined,
    category_id: search.category_id,
    uncategorised: search.uncategorised,
    subcategory_id: search.subcategory_id,
    service_id: search.service_id,
    issue_type_id: search.issue_type_id,
    impact: search.impact,
    urgency: search.urgency,
    team_id: search.team_id,
    department_id: search.department_id,
    owner_id: search.owner_id,
    tag: search.tag ?? '',
    sort: search.sort ?? '-updated',
  }
}

/** True when any filter other than the page and view is set. */
export function hasFilters(search: TicketSearch): boolean {
  const { page: _page, view: _view, ...rest } = search
  return Object.values(rest).some((value) => value !== undefined && value !== '')
}
