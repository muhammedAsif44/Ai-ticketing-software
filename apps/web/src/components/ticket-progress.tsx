import { Check, Lightbulb } from 'lucide-react'
import type { TicketStatus } from '@/lib/api/gen'
import { cn } from '@/lib/utils'

/** The road every ticket takes. "Waiting on customer" is a pause inside In progress. */
const STEPS: { statuses: TicketStatus[]; staff: string; customer: string }[] = [
  { statuses: ['NEW'], staff: 'New', customer: 'Received' },
  { statuses: ['ASSIGNED'], staff: 'Assigned', customer: 'With an agent' },
  { statuses: ['IN_PROGRESS', 'WAITING_CUSTOMER'], staff: 'In progress', customer: 'Being worked on' },
  { statuses: ['RESOLVED'], staff: 'Resolved', customer: 'Fixed' },
  { statuses: ['CLOSED'], staff: 'Closed', customer: 'Closed' },
]

/**
 * Where the ticket is on its way from New to Closed, as a row of steps.
 * Staff see the team's names for each step, customers the plain ones.
 */
export function TicketProgress({ status, customer }: { status: TicketStatus; customer: boolean }) {
  const current = STEPS.findIndex((step) => step.statuses.includes(status))
  const waiting = status === 'WAITING_CUSTOMER'
  return (
    <ol aria-label="Ticket progress" className="flex w-full max-w-2xl items-start">
      {STEPS.map((step, index) => {
        const done = index < current || status === 'CLOSED'
        const now = index === current
        const label =
          now && waiting ? (customer ? 'Waiting for you' : 'Waiting on customer') : customer ? step.customer : step.staff
        return (
          <li
            key={step.staff}
            aria-current={now ? 'step' : undefined}
            className="relative flex flex-1 flex-col items-center gap-1.5 text-center"
          >
            {index > 0 && (
              <span
                aria-hidden
                className={cn(
                  'absolute top-3 right-1/2 h-0.5 w-full -translate-y-1/2',
                  index <= current ? 'bg-primary' : 'bg-border',
                )}
              />
            )}
            <span
              className={cn(
                'relative z-1 flex size-6 items-center justify-center rounded-full border-2 text-xs font-semibold',
                done && 'border-primary bg-primary text-primary-foreground',
                now && !done && 'border-primary bg-background text-primary ring-4 ring-primary/15',
                !done && !now && 'border-border bg-background text-muted-foreground',
              )}
            >
              {done ? <Check className="size-3.5" aria-hidden /> : index + 1}
            </span>
            <span
              className={cn(
                'px-0.5 text-[11px] leading-tight sm:text-xs',
                now ? 'font-semibold text-foreground' : 'text-muted-foreground',
              )}
            >
              {label}
              {done && <span className="sr-only"> (done)</span>}
            </span>
          </li>
        )
      })}
    </ol>
  )
}

/** What the team should do next with a ticket in this status. */
const NEXT_STEP: Record<TicketStatus, string> = {
  NEW: 'Give it an owner: press Assign to me in the ticket details, or Change to pick someone.',
  ASSIGNED: 'Press Start work when the owner begins, so everyone can see it is being handled.',
  IN_PROGRESS:
    'Reply to the customer below. When the problem is solved, press Resolve and the customer is asked to confirm the fix.',
  WAITING_CUSTOMER:
    'Waiting for the customer to answer. Their reply moves the ticket back to In progress by itself.',
  RESOLVED:
    'Waiting for the customer to confirm the fix. It closes when they confirm, and reopens if they say it is not fixed.',
  CLOSED: 'Done. If the problem comes back, press Reopen.',
}

export function NextStep({ status }: { status: TicketStatus }) {
  return (
    <p className="flex items-start gap-2.5 rounded-lg border border-primary/20 bg-primary/5 px-3.5 py-2.5 text-sm">
      <Lightbulb className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
      <span>
        <span className="font-medium">Next step: </span>
        {NEXT_STEP[status]}
      </span>
    </p>
  )
}
