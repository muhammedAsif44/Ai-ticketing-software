import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { CircleHelp, Mail } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { errorMessage } from '@/lib/api/client'
import type { InboundEmailOut } from '@/lib/api/gen'
import {
  dismissReviewEmailMutation,
  fileReviewEmailMutation,
  listReviewEmailsOptions,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { guardPage } from '@/lib/guards'
import { formatDateTime } from '@/lib/tickets'

export const Route = createFileRoute('/_app/email-review')({
  beforeLoad: guardPage('/email-review'),
  component: EmailReviewPage,
})

function EmailReviewPage() {
  const emails = useQuery(listReviewEmailsOptions())
  return (
    <>
      <PageHeader
        title="Email review"
        description="Customer emails the system could not file by itself. Pick the project and turn each one into a ticket."
      />
      <HowEmailWorks />
      {emails.isPending ? (
        <ListSkeleton rows={3} />
      ) : emails.isError ? (
        <ErrorState message={errorMessage(emails.error)} onRetry={() => void emails.refetch()} />
      ) : emails.data.length === 0 ? (
        <EmptyState
          title="All caught up"
          description="No emails are waiting. When a customer's email needs a project choice, it shows up here."
        />
      ) : (
        <ul className="space-y-4" aria-label="Emails to review">
          {emails.data.map((email) => (
            <li key={email.id}>
              <ReviewCard email={email} />
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

/** A short, plain explanation of what happens to customer emails. */
function HowEmailWorks() {
  return (
    <details className="group rounded-xl border bg-card" open>
      <summary className="flex cursor-pointer list-none items-center gap-2 px-4 py-3 text-sm font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring sm:px-5">
        <CircleHelp className="size-4 text-primary" aria-hidden />
        How email works
        <span className="ml-auto text-xs font-normal text-muted-foreground group-open:hidden">Show</span>
        <span className="ml-auto hidden text-xs font-normal text-muted-foreground group-open:inline">Hide</span>
      </summary>
      <ol className="grid gap-3 border-t px-4 py-4 text-sm sm:grid-cols-2 sm:px-5 lg:grid-cols-4">
        {[
          ['A customer emails support', 'Only emails from people saved as customer contacts are read. Others are ignored.'],
          ['One project: ticket made', 'If their company has one active project, a ticket is created right away.'],
          ['Replies join the ticket', 'When a customer replies to one of our ticket emails, the reply is added to that ticket.'],
          ['Unsure: it lands here', 'If the company has several projects, or none, the email waits here for you to choose.'],
        ].map(([title, text], index) => (
          <li key={title} className="flex gap-3">
            <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-primary/10 text-xs font-semibold text-primary">
              {index + 1}
            </span>
            <span>
              <span className="block font-medium">{title}</span>
              <span className="text-muted-foreground">{text}</span>
            </span>
          </li>
        ))}
      </ol>
    </details>
  )
}

function ReviewCard({ email }: { email: InboundEmailOut }) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const file = useMutation(fileReviewEmailMutation())
  const dismiss = useMutation(dismissReviewEmailMutation())
  const [projectId, setProjectId] = useState(email.projects.length === 1 ? (email.projects[0]?.id ?? '') : '')
  const busy = file.isPending || dismiss.isPending
  const items = Object.fromEntries(email.projects.map((p) => [p.id, p.name]))

  async function makeTicket() {
    if (!projectId) {
      toast.error('Choose a project first.')
      return
    }
    try {
      const result = await file.mutateAsync({ path: { email_id: email.id }, body: { project_id: projectId } })
      await invalidate(queryClient, 'listReviewEmails', 'listTickets')
      toast.success(`${result.number} created.`)
      await navigate({ to: '/tickets/$ticketId', params: { ticketId: result.ticket_id } })
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  async function throwAway() {
    try {
      await dismiss.mutateAsync({ path: { email_id: email.id } })
      await invalidate(queryClient, 'listReviewEmails')
      toast.success('Email dismissed.')
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  const selectId = `project-${email.id}`
  return (
    <article className="space-y-3 rounded-xl border bg-card p-4 sm:p-5">
      <header className="space-y-1">
        <h2 className="flex items-start gap-2 font-medium break-words">
          <Mail className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
          {email.subject || '(no subject)'}
        </h2>
        <p className="text-sm text-muted-foreground break-words">
          {email.from_name ? `${email.from_name} <${email.from_address}>` : email.from_address}
          {email.customer_name && ` · ${email.customer_name}`} ·{' '}
          <time dateTime={email.received_at}>{formatDateTime(email.received_at)}</time>
        </p>
      </header>
      <p className="max-h-48 overflow-y-auto rounded-lg bg-muted/50 p-3 text-sm whitespace-pre-wrap break-words">
        {email.body || '(no text)'}
      </p>
      {email.reason && (
        <p className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-sm">
          <span className="font-medium">Why it is here: </span>
          {email.reason}
        </p>
      )}
      <p className="text-sm text-muted-foreground">
        {email.projects.length === 0
          ? 'This company has no active project yet. Add one under Customers, then reload this page to make the ticket. Press Dismiss if no ticket is needed.'
          : 'Read the email, choose the project it belongs to, then press Create ticket. Press Dismiss for spam or emails that need no ticket.'}
      </p>
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
        <div className="grid gap-1.5 sm:w-64">
          <label htmlFor={selectId} className="text-sm font-medium">
            Project
          </label>
          <Select items={items} value={projectId || null} onValueChange={(v) => setProjectId(String(v ?? ''))}>
            <SelectTrigger id={selectId} className="h-11 w-full sm:h-9" disabled={busy || email.projects.length === 0}>
              <SelectValue placeholder={email.projects.length ? 'Choose a project' : 'No active project'} />
            </SelectTrigger>
            <SelectContent>
              {email.projects.map((p) => (
                <SelectItem key={p.id} value={p.id}>
                  {p.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <Button className="h-11 sm:h-9" disabled={busy || !projectId} onClick={() => void makeTicket()}>
          {file.isPending ? 'Creating...' : 'Create ticket'}
        </Button>
        <Button variant="outline" className="h-11 sm:h-9" disabled={busy} onClick={() => void throwAway()}>
          Dismiss
        </Button>
      </div>
    </article>
  )
}
