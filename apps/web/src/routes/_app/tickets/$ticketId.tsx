import { t } from '@/lib/i18n'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, Link } from '@tanstack/react-router'
import { ArrowLeft, GitMerge, Pencil } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { toast } from 'sonner'
import { OverdueBadge, PriorityBadge, ReopenedBadge, StatusBadge } from '@/components/badges'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { Conversation } from '@/components/conversation'
import { CustomerActions, RatingStars } from '@/components/customer-actions'
import { ErrorState } from '@/components/page'
import { AssignDialog, EditTicketDialog, MergeDialog, PriorityDialog } from '@/components/ticket-dialogs'
import { NextStep, TicketProgress } from '@/components/ticket-progress'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api/client'
import type { CurrentUser, Level, TicketDetail, TicketStatus } from '@/lib/api/gen'
import {
  assignTicketMutation,
  changeStatusMutation,
  clearPriorityOverrideMutation,
  getHistoryOptions,
  getTicketOptions,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { can } from '@/lib/auth'
import { localName } from '@/lib/catalogue'
import { guardPage } from '@/lib/guards'
import {
  formatDateTime,
  LEVEL_LABEL,
  mainMove,
  moveLabel,
  PRIORITY_LABEL,
  REQUEST_TYPE_LABEL,
  SOURCE_LABEL,
  STATUS_LABEL,
} from '@/lib/tickets'

export const Route = createFileRoute('/_app/tickets/$ticketId')({
  beforeLoad: guardPage('/tickets'),
  component: TicketPage,
})

const TICKET_QUERIES = ['getTicket', 'getHistory', 'listTickets'] as const

function isStaff(user: CurrentUser): boolean {
  return user.role !== 'CUSTOMER'
}

/** Staff with the edit right, on a ticket that was not merged away. */
function mayEdit(user: CurrentUser, ticket: TicketDetail): boolean {
  return isStaff(user) && can(user, 'tickets', 'update') && ticket.merged_into === null
}

function TicketPage() {
  const { ticketId } = Route.useParams()
  const ticket = useQuery(getTicketOptions({ path: { ticket_id: ticketId } }))

  return (
    <>
      <Link
        to="/tickets"
        className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />{t('Tickets')}</Link>
      {ticket.isPending ? (
        <div className="space-y-4" aria-busy="true" aria-label={t('Loading')}>
          <Skeleton className="h-5 w-40" />
          <Skeleton className="h-9 w-full max-w-xl" />
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <Skeleton className="h-48 w-full" />
            <Skeleton className="h-72 w-full" />
          </div>
        </div>
      ) : ticket.isError ? (
        <ErrorState message={errorMessage(ticket.error)} onRetry={() => void ticket.refetch()} />
      ) : (
        <TicketView ticket={ticket.data} />
      )}
    </>
  )
}

function TicketView({ ticket }: { ticket: TicketDetail }) {
  const { user } = Route.useRouteContext()
  return (
    <>
      <TicketHeader ticket={ticket} />
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0 space-y-6">
          <section aria-labelledby="description-heading" className="rounded-xl border bg-card p-4 sm:p-5">
            <h2 id="description-heading" className="text-sm font-medium text-muted-foreground">{t('Description')}</h2>
            <p className="mt-2 max-w-[75ch] text-sm leading-relaxed break-words whitespace-pre-wrap"><bdi>{ticket.description}</bdi></p>
          </section>
          <Conversation ticket={ticket} user={user} />
          {isStaff(user) && <HistorySection ticketId={ticket.id} />}
        </div>
        <DetailsPanel ticket={ticket} />
      </div>
    </>
  )
}

function TicketHeader({ ticket }: { ticket: TicketDetail }) {
  const { user } = Route.useRouteContext()
  const [editing, setEditing] = useState(false)
  const [merging, setMerging] = useState(false)
  const editable = mayEdit(user, ticket)
  const canMerge = editable && can(user, 'tickets', 'delete') && ticket.status !== 'CLOSED'

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 space-y-2">
          <p className="text-sm font-medium text-muted-foreground tabular-nums">
            {[ticket.number, ticket.team?.name].filter(Boolean).join(' · ')}
          </p>
          <h1 className="text-2xl font-semibold tracking-tight break-words"><bdi>{ticket.title}</bdi></h1>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={ticket.status} customer={!isStaff(user)} />
            <PriorityBadge priority={ticket.priority} />
            {ticket.is_overdue && <OverdueBadge />}
            {ticket.reopen_count > 0 && <ReopenedBadge count={ticket.reopen_count} />}
          </div>
        </div>
        {(editable || canMerge) && (
          <div className="flex shrink-0 gap-2">
            {editable && (
              <Button variant="outline" onClick={() => setEditing(true)}>
                <Pencil aria-hidden />{t('Edit')}</Button>
            )}
            {canMerge && (
              <Button variant="outline" onClick={() => setMerging(true)}>
                <GitMerge aria-hidden />{t('Merge')}</Button>
            )}
          </div>
        )}
      </div>
      {ticket.merged_into && (
        <p
          role="status"
          className="rounded-lg border border-primary/30 bg-primary/5 px-4 py-3 text-sm"
        >{t('Merged into')}{' '}
          <Link
            to="/tickets/$ticketId"
            params={{ ticketId: ticket.merged_into.id }}
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            {ticket.merged_into.number}: {ticket.merged_into.title}
          </Link>{t('. Its messages are there now.')}</p>
      )}
      {!ticket.merged_into && (
        <div className="rounded-xl border bg-card px-3 py-4 sm:px-5">
          <TicketProgress status={ticket.status} customer={!isStaff(user)} />
        </div>
      )}
      {editable && <NextStep status={ticket.status} />}
      {ticket.allowed_statuses.length > 0 && <StatusActions ticket={ticket} />}
      {!isStaff(user) && <CustomerActions ticket={ticket} />}
      {editable && <EditTicketDialog ticket={ticket} open={editing} onOpenChange={setEditing} />}
      {canMerge && <MergeDialog ticket={ticket} open={merging} onOpenChange={setMerging} />}
    </div>
  )
}

function StatusActions({ ticket }: { ticket: TicketDetail }) {
  const queryClient = useQueryClient()
  const move = useMutation(changeStatusMutation())
  const [closing, setClosing] = useState(false)
  const main = mainMove(ticket.status, ticket.allowed_statuses)

  async function moveTo(status: TicketStatus) {
    try {
      await move.mutateAsync({ path: { ticket_id: ticket.id }, body: { status } })
      await invalidate(queryClient, ...TICKET_QUERIES)
      toast.success(t('{{number}} is now {{status}}.', { number: ticket.number, status: STATUS_LABEL[status].toLowerCase() }))
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <div role="group" aria-label={t('Change status')} className="flex flex-wrap gap-2">
      {ticket.allowed_statuses.map((status) => (
        <Button
          key={status}
          variant={status === main ? 'default' : 'outline'}
          disabled={move.isPending}
          onClick={() => (status === 'CLOSED' ? setClosing(true) : void moveTo(status).catch(() => {}))}
        >
          {moveLabel(ticket.status, status)}
        </Button>
      ))}
      <ConfirmDialog
        open={closing}
        onOpenChange={setClosing}
        title={t('Close {{number}}?', { number: ticket.number })}
        description={t('It leaves the open lists. You can reopen it later if needed.')}
        confirmLabel={t('Close ticket')}
        onConfirm={() => moveTo('CLOSED')}
      />
    </div>
  )
}

function DetailsPanel({ ticket }: { ticket: TicketDetail }) {
  const { user } = Route.useRouteContext()
  const queryClient = useQueryClient()
  const assign = useMutation(assignTicketMutation())
  const [assigning, setAssigning] = useState(false)
  const editable = mayEdit(user, ticket)

  async function takeIt() {
    try {
      await assign.mutateAsync({
        path: { ticket_id: ticket.id },
        body: { owner_id: user.id, helper_ids: ticket.helpers.map((h) => h.id).filter((id) => id !== user.id) },
      })
      await invalidate(queryClient, ...TICKET_QUERIES)
      toast.success(t('You own {{number}} now.', { number: ticket.number }))
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <aside aria-label={t('Ticket details')} className="rounded-xl border bg-card p-4 sm:p-5 lg:sticky lg:top-20">
      <dl className="grid gap-4 text-sm">
        <Item
          label={t('Owner')}
          action={
            editable && (
              <Button size="sm" variant="ghost" onClick={() => setAssigning(true)}>{t('Change')}</Button>
            )
          }
        >
          {ticket.owner ? ticket.owner.full_name : <span className="text-muted-foreground">{t('Nobody yet')}</span>}
          {editable && !ticket.owner && (
            <Button
              size="sm"
              variant="outline"
              className="mt-2 w-full"
              disabled={assign.isPending}
              onClick={() => void takeIt()}
            >{t('Assign to me')}</Button>
          )}
        </Item>
        <Item label={t('Helpers')}>
          {ticket.helpers.length > 0 ? (
            <ul className="space-y-0.5">
              {ticket.helpers.map((h) => (
                <li key={h.id}>{h.full_name}</li>
              ))}
            </ul>
          ) : (
            <span className="text-muted-foreground">{t('None')}</span>
          )}
        </Item>
        <PriorityItem ticket={ticket} editable={editable} />
        {ticket.triage && (
          <div className="grid grid-cols-2 gap-4">
            <Item label={t('Impact')}>{levelText(ticket.triage.impact)}</Item>
            <Item label={t('Urgency')}>{levelText(ticket.triage.urgency)}</Item>
          </div>
        )}
        <Item label={t('Request type')}>{REQUEST_TYPE_LABEL[ticket.request_type]}</Item>
        {ticket.issue_type && <Item label={t('Issue type')}>{localName(ticket.issue_type)}</Item>}
        <Item label={t('Category')}>
          <NameOrNone value={ticket.category} none={t('Not categorised')} />
          {ticket.subcategory && (
            <span className="block text-xs text-muted-foreground">{localName(ticket.subcategory)}</span>
          )}
        </Item>
        {ticket.service && <Item label={t('Service')}>{localName(ticket.service)}</Item>}
        {isStaff(user) && (
          <Item label={t('Tags')}>
            {ticket.tags.length > 0 ? (
              <ul className="flex flex-wrap gap-1.5" aria-label={t('Tags')}>
                {ticket.tags.map((tag) => (
                  <li key={tag} className="max-w-full rounded-full bg-secondary px-2.5 py-0.5 text-xs font-medium break-all">
                    {tag}
                  </li>
                ))}
              </ul>
            ) : (
              <span className="text-muted-foreground">{t('No tags')}</span>
            )}
          </Item>
        )}
        <Item label={t('Due')}>
          {ticket.due_at ? (
            <span className="flex flex-wrap items-center gap-2">
              <time dateTime={ticket.due_at}>{formatDateTime(ticket.due_at)}</time>
              {ticket.is_overdue && <OverdueBadge />}
            </span>
          ) : (
            <span className="text-muted-foreground">{t('No due date')}</span>
          )}
        </Item>
        <Item label={t('Team')}>
          {isStaff(user) && ticket.team && can(user, 'organisation', 'read') ? (
            <Link to="/organisation/teams/$teamId" params={{ teamId: ticket.team.id }} className="font-medium hover:underline">
              {ticket.team.name}
            </Link>
          ) : (
            <NameOrNone value={ticket.team} none={t('No team yet')} />
          )}
        </Item>
        <Item label={t('Department')}>
          <NameOrNone value={ticket.department} none={t('Not set')} />
        </Item>
        <Item label={t('Location')}>
          <NameOrNone value={ticket.location} none={t('Not set')} />
        </Item>
        <Item label={t('Raised by')}>
          {ticket.created_by.full_name}
          <span className="block text-xs text-muted-foreground">
            {SOURCE_LABEL[ticket.source]} · {formatDateTime(ticket.created_at)}
          </span>
        </Item>
        {ticket.resolved_at && <Item label={t('Resolved')}>{formatDateTime(ticket.resolved_at)}</Item>}
        {ticket.closed_at && <Item label={t('Closed')}>{formatDateTime(ticket.closed_at)}</Item>}
        {isStaff(user) && ticket.rating && (
          <Item label={t('Requester rating')}>
            <RatingStars score={ticket.rating.score} />
            {ticket.rating.comment && (
              <span className="mt-1 block text-sm whitespace-pre-wrap">{ticket.rating.comment}</span>
            )}
          </Item>
        )}
      </dl>
      {editable && <AssignDialog ticket={ticket} open={assigning} onOpenChange={setAssigning} />}
    </aside>
  )
}

const levelText = (level: Level | null) =>
  level ? LEVEL_LABEL[level] : <span className="text-muted-foreground">{t('Not set')}</span>

/** The priority, and for staff where it comes from: the matrix or a person. */
function PriorityItem({ ticket, editable }: { ticket: TicketDetail; editable: boolean }) {
  const queryClient = useQueryClient()
  const clear = useMutation(clearPriorityOverrideMutation())
  const [changing, setChanging] = useState(false)
  const { triage } = ticket

  async function followMatrix() {
    try {
      await clear.mutateAsync({ path: { ticket_id: ticket.id } })
      await invalidate(queryClient, ...TICKET_QUERIES)
      toast.success(t('The priority follows impact and urgency again.'))
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <>
      <Item
        label={t('Priority')}
        action={
          editable && (
            <Button
              size="sm"
              variant="ghost"
              aria-label={t('Change priority')}
              onClick={() => setChanging(true)}
            >
              {t('Change')}
            </Button>
          )
        }
      >
        <PriorityBadge priority={ticket.priority} />
        {triage?.overridden && (
          <div className="mt-1 space-y-2 text-xs text-muted-foreground">
            <p className="whitespace-pre-wrap">
              {t('Set by hand:')} <bdi>{triage.reason}</bdi>
            </p>
            {editable && triage.matrix_priority && (
              <Button
                size="sm"
                variant="outline"
                className="w-full"
                disabled={clear.isPending}
                onClick={() => void followMatrix()}
              >
                {t('Use the matrix: {{priority}}', { priority: PRIORITY_LABEL[triage.matrix_priority] })}
              </Button>
            )}
          </div>
        )}
      </Item>
      {changing && <PriorityDialog ticket={ticket} onClose={() => setChanging(false)} />}
    </>
  )
}

function NameOrNone({ value, none }: { value: { name: string; name_ar?: string } | null; none: string }) {
  return value ? localName(value) : <span className="text-muted-foreground">{none}</span>
}

function Item({ label, action, children }: { label: string; action?: ReactNode; children: ReactNode }) {
  return (
    <div className="grid gap-1">
      <div className="flex min-h-7 items-center justify-between gap-2">
        <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
        {action}
      </div>
      <dd className="min-w-0 break-words">{children}</dd>
    </div>
  )
}

function HistorySection({ ticketId }: { ticketId: string }) {
  const history = useQuery(getHistoryOptions({ path: { ticket_id: ticketId } }))
  return (
    <section aria-labelledby="history-heading" className="rounded-xl border bg-card p-4 sm:p-5">
      <h2 id="history-heading" className="text-sm font-medium text-muted-foreground">{t('History')}</h2>
      {history.isPending ? (
        <div className="mt-3 space-y-3" aria-busy="true" aria-label={t('Loading')}>
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
        </div>
      ) : history.isError ? (
        <p role="alert" className="mt-3 text-sm text-destructive">
          {errorMessage(history.error)}
        </p>
      ) : history.data.length === 0 ? (
        <p className="mt-3 text-sm text-muted-foreground">{t('No changes yet.')}</p>
      ) : (
        <ol className="mt-4 space-y-4 border-s ps-5">
          {history.data.map((entry) => (
            <li key={entry.id} className="relative">
              <span
                className="absolute top-1.5 -start-[1.6rem] size-2.5 rounded-full bg-primary ring-4 ring-card"
                aria-hidden
              />
              <p className="text-sm font-medium break-words"><bdi>{entry.summary}</bdi></p>
              <p className="text-xs text-muted-foreground">
                {entry.actor?.full_name ?? t('System')} ·{' '}
                <time dateTime={entry.created_at}>{formatDateTime(entry.created_at)}</time>
              </p>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
