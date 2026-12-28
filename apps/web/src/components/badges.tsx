import {
  CheckCircle2,
  CircleDot,
  Clock,
  Hourglass,
  type LucideIcon,
  PlayCircle,
  UserCheck,
  ChevronsUp,
  ChevronUp,
  Equal,
  ChevronDown,
  Lock,
} from 'lucide-react'
import type { TicketSummary } from '@/lib/api/data'
import { cn } from '@/lib/utils'

type Status = TicketSummary['status']
type Priority = TicketSummary['priority']

// Text + icon + colour: the meaning never depends on colour alone.
const STATUS: Record<Status, { label: string; icon: LucideIcon; className: string }> = {
  NEW: { label: 'New', icon: CircleDot, className: 'bg-sky-500/10 text-sky-700 dark:text-sky-300' },
  ASSIGNED: { label: 'Assigned', icon: UserCheck, className: 'bg-indigo-500/10 text-indigo-700 dark:text-indigo-300' },
  IN_PROGRESS: { label: 'In progress', icon: PlayCircle, className: 'bg-amber-500/10 text-amber-800 dark:text-amber-300' },
  WAITING_CUSTOMER: { label: 'Waiting on customer', icon: Hourglass, className: 'bg-purple-500/10 text-purple-700 dark:text-purple-300' },
  RESOLVED: { label: 'Resolved', icon: CheckCircle2, className: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300' },
  CLOSED: { label: 'Closed', icon: Lock, className: 'bg-muted text-muted-foreground' },
}

const PRIORITY: Record<Priority, { label: string; icon: LucideIcon; className: string }> = {
  CRITICAL: { label: 'Critical', icon: ChevronsUp, className: 'text-red-700 dark:text-red-400' },
  HIGH: { label: 'High', icon: ChevronUp, className: 'text-orange-700 dark:text-orange-400' },
  MEDIUM: { label: 'Medium', icon: Equal, className: 'text-yellow-700 dark:text-yellow-400' },
  LOW: { label: 'Low', icon: ChevronDown, className: 'text-muted-foreground' },
}

export function StatusBadge({ status }: { status: Status }) {
  const s = STATUS[status]
  return (
    <span className={cn('inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap', s.className)}>
      <s.icon className="size-3.5" aria-hidden />
      {s.label}
    </span>
  )
}

export function PriorityBadge({ priority }: { priority: Priority }) {
  const p = PRIORITY[priority]
  return (
    <span className={cn('inline-flex items-center gap-1 text-xs font-medium whitespace-nowrap', p.className)}>
      <p.icon className="size-3.5" aria-hidden />
      {p.label}
    </span>
  )
}

export function OverdueBadge() {
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-red-500/10 px-2 py-0.5 text-xs font-medium text-red-700 dark:text-red-400">
      <Clock className="size-3.5" aria-hidden />
      Overdue
    </span>
  )
}
