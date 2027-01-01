import { t } from '@/lib/i18n'
import {
  CheckCircle2,
  ChevronDown,
  ChevronsUp,
  ChevronUp,
  CircleDot,
  Clock,
  Equal,
  Hourglass,
  Lock,
  type LucideIcon,
  PlayCircle,
  RotateCcw,
  UserCheck,
} from 'lucide-react'
import type { TicketPriority, TicketStatus } from '@/lib/api/gen'
import { PRIORITY_LABEL, statusLabels } from '@/lib/tickets'
import { cn } from '@/lib/utils'

// Text + icon + colour: the meaning never depends on colour alone.
const STATUS: Record<TicketStatus, { icon: LucideIcon; className: string }> = {
  NEW: { icon: CircleDot, className: 'bg-sky-500/10 text-sky-700 dark:text-sky-300' },
  ASSIGNED: { icon: UserCheck, className: 'bg-indigo-500/10 text-indigo-700 dark:text-indigo-300' },
  IN_PROGRESS: { icon: PlayCircle, className: 'bg-amber-500/10 text-amber-800 dark:text-amber-300' },
  WAITING_CUSTOMER: { icon: Hourglass, className: 'bg-purple-500/10 text-purple-700 dark:text-purple-300' },
  RESOLVED: { icon: CheckCircle2, className: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300' },
  CLOSED: { icon: Lock, className: 'bg-muted text-muted-foreground' },
}

const PRIORITY: Record<TicketPriority, { icon: LucideIcon; className: string }> = {
  CRITICAL: { icon: ChevronsUp, className: 'text-red-700 dark:text-red-400' },
  HIGH: { icon: ChevronUp, className: 'text-orange-700 dark:text-orange-400' },
  MEDIUM: { icon: Equal, className: 'text-yellow-700 dark:text-yellow-400' },
  LOW: { icon: ChevronDown, className: 'text-muted-foreground' },
}

const PILL = 'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap'

/** `customer` shows the plain names customers see ("Waiting for you"). */
export function StatusBadge({
  status,
  label,
  customer = false,
}: {
  status: TicketStatus
  label?: string
  customer?: boolean
}) {
  const s = STATUS[status]
  return (
    <span className={cn(PILL, s.className)}>
      <s.icon className="size-3.5" aria-hidden />
      {label ?? statusLabels(customer)[status]}
    </span>
  )
}

export function PriorityBadge({ priority }: { priority: TicketPriority }) {
  const p = PRIORITY[priority]
  return (
    <span className={cn('inline-flex items-center gap-1 text-xs font-medium whitespace-nowrap', p.className)}>
      <p.icon className="size-3.5" aria-hidden />
      {PRIORITY_LABEL[priority]}
    </span>
  )
}

export function OverdueBadge() {
  return (
    <span className={cn(PILL, 'bg-red-500/10 text-red-700 dark:text-red-400')}>
      <Clock className="size-3.5" aria-hidden />{t('Overdue')}</span>
  )
}

export function ReopenedBadge({ count }: { count: number }) {
  return (
    <span className={cn(PILL, 'bg-orange-500/10 text-orange-800 dark:text-orange-300')}>
      <RotateCcw className="size-3.5" aria-hidden />
      {count === 1 ? t('Reopened once') : t('Reopened {{count}} times', { count })}
    </span>
  )
}
