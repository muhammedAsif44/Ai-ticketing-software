import { z } from 'zod'
import type { Level, RequestType, TicketDetail, TicketUpdate } from '@/lib/api/gen'
import { t } from '@/lib/i18n'
import { idOrNull, NONE } from '@/lib/organisation'

/** What a ticket is about. Spread into the schema of a ticket form. */
export const classificationShape = {
  request_type: z.string().min(1, t('Choose a request type.')),
  category_id: z.string().min(1, t('Choose a category.')),
  subcategory_id: z.string(),
  service_id: z.string(),
  issue_type_id: z.string(),
  impact: z.string(),
  urgency: z.string(),
}
const schema = z.object(classificationShape)
export type ClassificationValues = z.infer<typeof schema>

/** Form values of a saved ticket, or the starting values of a new one. */
export function classificationValues(ticket?: TicketDetail): ClassificationValues {
  return {
    request_type: ticket?.request_type ?? '',
    category_id: ticket?.category?.id ?? NONE,
    subcategory_id: ticket?.subcategory?.id ?? NONE,
    service_id: ticket?.service?.id ?? NONE,
    issue_type_id: ticket?.issue_type?.id ?? NONE,
    impact: ticket ? (ticket.triage?.impact ?? '') : 'MEDIUM',
    urgency: ticket ? (ticket.triage?.urgency ?? '') : 'MEDIUM',
  }
}

/** The request body for these values. Only staff send impact and urgency. */
export function classificationBody(values: ClassificationValues, staff: boolean) {
  const level = (value: string) => (staff && value ? (value as Level) : undefined)
  return {
    request_type: values.request_type as RequestType,
    category_id: idOrNull(values.category_id),
    subcategory_id: idOrNull(values.subcategory_id),
    service_id: idOrNull(values.service_id),
    issue_type_id: isIncident(values.request_type) ? idOrNull(values.issue_type_id) : null,
    impact: level(values.impact),
    urgency: level(values.urgency),
  } satisfies TicketUpdate
}

export const isIncident = (requestType: string) => requestType === 'INCIDENT'
