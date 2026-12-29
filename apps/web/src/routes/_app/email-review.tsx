import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { Mail } from 'lucide-react'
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
        description="Emails from customer contacts whose company has more than one project. Choose the project to make a ticket."
      />
      {emails.isPending ? (
        <ListSkeleton rows={3} />
      ) : emails.isError ? (
        <ErrorState message={errorMessage(emails.error)} onRetry={() => void emails.refetch()} />
      ) : emails.data.length === 0 ? (
        <EmptyState title="Nothing to review" description="New emails that need a project choice show up here." />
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
      {email.reason && <p className="text-xs text-muted-foreground">{email.reason}</p>}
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
