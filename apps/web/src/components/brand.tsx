import { LifeBuoy } from 'lucide-react'
import { cn } from '@/lib/utils'

export const APP_NAME = 'Ticketing System'

/** The app's logo tile: a teal square with a life buoy. */
export function BrandMark({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        'flex size-8 shrink-0 items-center justify-center rounded-lg bg-sidebar-primary text-sidebar-primary-foreground',
        className,
      )}
    >
      <LifeBuoy className="size-4" aria-hidden />
    </span>
  )
}
