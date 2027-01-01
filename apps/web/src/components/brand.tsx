import { t } from '@/lib/i18n'
import { cn } from '@/lib/utils'

export const APP_NAME = t('IT Helpdesk')

// Temporary copies cut from the proposal mock-ups. Replace the two files in
// public/ with the official artwork; nothing else needs to change.
const LOGO = '/adsc-logo.png'
const MARK = '/adsc-mark.png'

/**
 * The Abu Dhabi Sports Council logo: the full lockup, or only the falcon where
 * there is no room. The white backing keeps the navy lettering readable on dark pages.
 */
export function Logo({ compact = false, className }: { compact?: boolean; className?: string }) {
  return (
    <img
      src={compact ? MARK : LOGO}
      alt={t('Abu Dhabi Sports Council')}
      className={cn('w-auto shrink-0 rounded-md bg-white object-contain p-0.5', compact ? 'h-8' : 'h-12', className)}
    />
  )
}
