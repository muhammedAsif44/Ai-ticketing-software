import { t, formatList, locale } from '@/lib/i18n'
import { toast } from 'sonner'
import type { Level, RequestType, TicketPriority, TicketSource, TicketStatus } from '@/lib/api/gen'

/** Anything with a status and a due date: a list row or a full ticket. */
type Timed = { status: TicketStatus; due_at: string | null }

export const STATUS_LABEL: Record<TicketStatus, string> = {
  NEW: t('New'),
  ASSIGNED: t('Assigned'),
  IN_PROGRESS: t('In progress'),
  WAITING_CUSTOMER: t('Pending user'),
  RESOLVED: t('Resolved'),
  CLOSED: t('Closed'),
}

/** Plain names for requesters: what the status means for them, not how staff work. */
export const CUSTOMER_STATUS_LABEL: Record<TicketStatus, string> = {
  NEW: t('Received'),
  ASSIGNED: t('With an agent'),
  IN_PROGRESS: t('Being worked on'),
  WAITING_CUSTOMER: t('Waiting for you'),
  RESOLVED: t('Fixed: please confirm'),
  CLOSED: t('Closed'),
}

/** The status names this viewer should see. */
export function statusLabels(customer: boolean): Record<TicketStatus, string> {
  return customer ? CUSTOMER_STATUS_LABEL : STATUS_LABEL
}

export const PRIORITY_LABEL: Record<TicketPriority, string> = {
  CRITICAL: t('Critical'),
  HIGH: t('High'),
  MEDIUM: t('Medium'),
  LOW: t('Low'),
}

/** Highest first, the order drop-downs and settings use. */
export const PRIORITIES: readonly TicketPriority[] = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']

/** For drop-downs, highest first. */
export const PRIORITY_ITEMS = Object.fromEntries(PRIORITIES.map((p) => [p, PRIORITY_LABEL[p]]))

/** Impact and urgency. */
export const LEVEL_LABEL: Record<Level, string> = {
  HIGH: t('High'),
  MEDIUM: t('Medium'),
  LOW: t('Low'),
}

export const LEVELS: readonly Level[] = ['HIGH', 'MEDIUM', 'LOW']

export const REQUEST_TYPE_LABEL: Record<RequestType, string> = {
  INCIDENT: t('Incident'),
  SERVICE_REQUEST: t('Service request'),
  QUESTION: t('Question'),
}

export const SOURCE_LABEL: Record<TicketSource, string> = {
  PORTAL: t('Portal'),
  EMAIL: t('Email'),
  MANUAL: t('Added by staff'),
}

/** Same limit as the API (TicketCreate.tags). */
export const MAX_TAGS = 10

/** A tag the way the API stores it: trimmed, single spaces, lower case. */
export function cleanTag(raw: string): string {
  return raw.trim().split(/\s+/).join(' ').toLowerCase().slice(0, 50)
}

const DONE: readonly TicketStatus[] = ['RESOLVED', 'CLOSED']

/** Not resolved or closed yet. */
export function isOpen(t: Timed): boolean {
  return !DONE.includes(t.status)
}

/** Past its due date and still open. */
export function isOverdue(t: Timed): boolean {
  return t.due_at !== null && new Date(t.due_at) < new Date() && isOpen(t)
}

/** Button text for moving a ticket from one status to another. */
export function moveLabel(from: TicketStatus, to: TicketStatus): string {
  switch (to) {
    case 'NEW':
      return t('New')
    case 'ASSIGNED':
      return t('Mark assigned')
    case 'IN_PROGRESS':
      if (DONE.includes(from)) return t('Reopen')
      return from === 'WAITING_CUSTOMER' ? t('Resume work') : t('Start work')
    case 'WAITING_CUSTOMER':
      return t('Wait for user')
    case 'RESOLVED':
      return t('Resolve')
    case 'CLOSED':
      return t('Close')
  }
}

/** The move shown as the main button: work going forward, never a close or a reopen. */
export function mainMove(from: TicketStatus, allowed: readonly TicketStatus[]): TicketStatus | undefined {
  if (allowed.includes('RESOLVED')) return 'RESOLVED'
  if (allowed.includes('IN_PROGRESS') && !DONE.includes(from)) return 'IN_PROGRESS'
  if (allowed.includes('ASSIGNED')) return 'ASSIGNED'
  return undefined
}

const dateTimeFormat = new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' })

/** "5 Jan 2027, 10:00" in the viewer's own time zone. */
export function formatDateTime(iso: string): string {
  return dateTimeFormat.format(new Date(iso))
}

/** "2.4 MB", "830 KB" */
export function formatSize(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

/** Same limits as the API (app/core/config.py). The API checks again. */
export const MAX_FILE_BYTES = 10 * 1024 * 1024
export const MAX_FILES = 5
/**
 * Files picked so far plus newly picked ones, keeping the limits above.
 * Says with a toast which files were left out and why.
 */
export function addPickedFiles(current: File[], picked: File[]): File[] {
  const tooBig = picked.filter((f) => f.size > MAX_FILE_BYTES)
  if (tooBig.length > 0) toast.error(t('{{names}}: larger than 10 MB.', { names: formatList(tooBig.map((f) => f.name)) }))
  const next = [...current, ...picked.filter((f) => f.size <= MAX_FILE_BYTES)]
  if (next.length > MAX_FILES) toast.error(t('Attach at most {{max}} files at once.', { max: MAX_FILES }))
  return next.slice(0, MAX_FILES)
}

export const FILE_ACCEPT = '.png,.jpg,.jpeg,.gif,.webp,.pdf,.docx,.xlsx,.pptx,.zip,.txt,.log,.csv,.json,.md'
