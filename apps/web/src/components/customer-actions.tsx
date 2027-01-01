import { t } from '@/lib/i18n'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Hourglass, RotateCcw, Star } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Textarea } from '@/components/ui/textarea'
import { errorMessage } from '@/lib/api/client'
import type { RatingOut, TicketDetail } from '@/lib/api/gen'
import {
  confirmFixedMutation,
  rateTicketMutation,
  reopenTicketMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { formatDateTime } from '@/lib/tickets'
import { cn } from '@/lib/utils'

const QUERIES = ['getTicket', 'listTickets', 'listMessages', 'getDashboard'] as const
const SCORES = [1, 2, 3, 4, 5] as const

/** The next step a customer can take on their ticket, if there is one. */
export function CustomerActions({ ticket }: { ticket: TicketDetail }) {
  if (ticket.merged_into) return null
  switch (ticket.status) {
    case 'WAITING_CUSTOMER':
      return (
        <p role="status" className="flex gap-2 rounded-lg border border-primary/30 bg-primary/5 px-4 py-3 text-sm">
          <Hourglass className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />{t('The support team needs an answer from you. Reply below and the ticket goes back to them.')}</p>
      )
    case 'RESOLVED':
      return <ConfirmFix ticket={ticket} />
    case 'CLOSED':
      return <ClosedTicket ticket={ticket} />
    default:
      return null
  }
}

function ConfirmFix({ ticket }: { ticket: TicketDetail }) {
  const queryClient = useQueryClient()
  const confirm = useMutation(confirmFixedMutation())
  const [reopening, setReopening] = useState(false)

  async function yes() {
    try {
      await confirm.mutateAsync({ path: { ticket_id: ticket.id } })
      await invalidate(queryClient, ...QUERIES)
      toast.success(t('Thanks for confirming. The ticket is closed.'))
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <section
      aria-labelledby="confirm-heading"
      className="rounded-xl border border-primary/30 bg-primary/5 p-4 sm:p-5"
    >
      <h2 id="confirm-heading" className="flex items-center gap-2 font-medium">
        <CheckCircle2 className="size-5 shrink-0 text-primary" aria-hidden />{t('The support team marked this as fixed')}</h2>
      <p className="mt-1 text-sm text-muted-foreground">{t('Is it working for you now?')}</p>
      <div className="mt-4 flex flex-col gap-2 sm:flex-row">
        <Button className="h-11 sm:h-9" disabled={confirm.isPending} onClick={() => void yes()}>
          {confirm.isPending ? t('Saving...') : t("Yes, it's fixed")}
        </Button>
        <Button
          variant="outline"
          className="h-11 bg-background sm:h-9"
          disabled={confirm.isPending}
          onClick={() => setReopening(true)}
        >{t('Still not fixed')}</Button>
      </div>
      <ReopenDialog ticket={ticket} open={reopening} onOpenChange={setReopening} title={t('What is still wrong?')} />
    </section>
  )
}

function ClosedTicket({ ticket }: { ticket: TicketDetail }) {
  const [reopening, setReopening] = useState(false)
  return (
    <section aria-label={t('Closed ticket')} className="space-y-4 rounded-xl border bg-card p-4 sm:p-5">
      {ticket.rating ? <RatingView rating={ticket.rating} /> : <RatingForm ticket={ticket} />}
      <div className="flex flex-col gap-2 border-t pt-4 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-muted-foreground">{t('Is the problem back?')}</p>
        <Button variant="outline" className="h-11 sm:h-9" onClick={() => setReopening(true)}>
          <RotateCcw aria-hidden />{t('Reopen ticket')}</Button>
      </div>
      <ReopenDialog ticket={ticket} open={reopening} onOpenChange={setReopening} title={t('Reopen this ticket?')} />
    </section>
  )
}

/** Five stars, filled up to the score. Read out as "4 out of 5 stars". */
export function RatingStars({ score, className }: { score: number; className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-0.5', className)} role="img" aria-label={t('{{score}} out of 5 stars', { score })}>
      {SCORES.map((n) => (
        <Star
          key={n}
          className={cn('size-4', n <= score ? 'fill-amber-400 text-amber-500' : 'text-muted-foreground/40')}
          aria-hidden
        />
      ))}
    </span>
  )
}

function RatingView({ rating }: { rating: RatingOut }) {
  return (
    <div className="space-y-1">
      <h2 className="font-medium">{t('Your rating')}</h2>
      <p className="flex items-center gap-2 text-sm">
        <RatingStars score={rating.score} className="[&_svg]:size-5" />
        <span>{t('You rated this {{score}} out of 5', { score: rating.score })}</span>
      </p>
      {rating.comment && <p className="text-sm break-words whitespace-pre-wrap"><bdi>{rating.comment}</bdi></p>}
      <p className="text-xs text-muted-foreground">{t('Sent')}{' '}<time dateTime={rating.created_at}>{formatDateTime(rating.created_at)}</time>
      </p>
    </div>
  )
}

function RatingForm({ ticket }: { ticket: TicketDetail }) {
  const queryClient = useQueryClient()
  const rate = useMutation(rateTicketMutation())
  const [score, setScore] = useState(0)
  const [comment, setComment] = useState('')
  const [error, setError] = useState('')

  async function submit() {
    if (score === 0) {
      setError(t('Choose from 1 to 5 stars.'))
      return
    }
    try {
      await rate.mutateAsync({
        path: { ticket_id: ticket.id },
        body: { score, comment: comment.trim() || null },
      })
      await invalidate(queryClient, ...QUERIES)
      toast.success(t('Thanks for your rating.'))
    } catch (err) {
      toast.error(errorMessage(err))
    }
  }

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void submit()
      }}
      className="space-y-3"
    >
      <div>
        <h2 className="font-medium">{t('How did we do?')}</h2>
        <p className="text-sm text-muted-foreground">{t('Rate the help you got on this ticket.')}</p>
      </div>
      <div role="group" aria-label={t('Rating')} aria-describedby={error ? 'rating-error' : undefined} className="flex gap-1">
        {SCORES.map((n) => (
          <button
            key={n}
            type="button"
            aria-pressed={score === n}
            aria-label={n === 1 ? t('1 star') : t('{{count}} stars', { count: n })}
            onClick={() => {
              setScore(n)
              setError('')
            }}
            className="grid size-11 place-items-center rounded-lg outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Star
              className={cn('size-7', n <= score ? 'fill-amber-400 text-amber-500' : 'text-muted-foreground')}
              aria-hidden
            />
          </button>
        ))}
      </div>
      {error && (
        <p id="rating-error" role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <div className="space-y-1.5">
        <label htmlFor="rating-comment" className="text-sm font-medium">{t('Comment (optional)')}</label>
        <Textarea
          id="rating-comment"
          rows={3}
          maxLength={2000}
          value={comment}
          onChange={(event) => setComment(event.target.value)}
        />
      </div>
      <Button type="submit" className="h-11 w-full sm:h-9 sm:w-auto" disabled={rate.isPending}>
        {rate.isPending ? t('Sending...') : t('Send rating')}
      </Button>
    </form>
  )
}

function ReopenDialog({
  ticket,
  open,
  onOpenChange,
  title,
}: {
  ticket: TicketDetail
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{t('The ticket goes back to the support team. What you write here is added to the conversation.')}</DialogDescription>
        </DialogHeader>
        <ReopenForm ticket={ticket} onDone={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  )
}

/** Inside the dialog, so the text resets each time it opens. */
function ReopenForm({ ticket, onDone }: { ticket: TicketDetail; onDone: () => void }) {
  const queryClient = useQueryClient()
  const reopen = useMutation(reopenTicketMutation())
  const [reason, setReason] = useState('')

  async function submit() {
    try {
      await reopen.mutateAsync({ path: { ticket_id: ticket.id }, body: { reason: reason.trim() || null } })
      await invalidate(queryClient, ...QUERIES)
      toast.success(t('{{number}} is open again.', { number: ticket.number }))
      onDone()
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void submit()
      }}
      className="space-y-4"
    >
      <div className="space-y-1.5">
        <label htmlFor="reopen-reason" className="text-sm font-medium">{t('What is still wrong? (optional)')}</label>
        <Textarea
          id="reopen-reason"
          rows={4}
          maxLength={20000}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          placeholder={t('For example: the error is back since this morning.')}
        />
      </div>
      <DialogFooter>
        <DialogClose render={<Button type="button" variant="outline" disabled={reopen.isPending} />}>{t('Cancel')}</DialogClose>
        <Button type="submit" disabled={reopen.isPending}>
          {reopen.isPending ? t('Reopening...') : t('Reopen ticket')}
        </Button>
      </DialogFooter>
    </form>
  )
}
