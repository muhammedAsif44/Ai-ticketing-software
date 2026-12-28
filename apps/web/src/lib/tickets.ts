import type { TicketSummary } from '@/lib/api/gen'

/** Not resolved or closed yet. */
export function isOpen(t: TicketSummary): boolean {
  return t.status !== 'RESOLVED' && t.status !== 'CLOSED'
}

/** Past its due date and still open. */
export function isOverdue(t: TicketSummary): boolean {
  return t.due_at !== null && new Date(t.due_at) < new Date() && isOpen(t)
}
