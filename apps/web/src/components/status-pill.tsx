import { t } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/** Active / Deactivated / Invite sent, as text plus colour (never colour alone). */
export function StatusPill({ active, invited = false }: { active: boolean; invited?: boolean }) {
  const label = !active ? t('Deactivated') : invited ? t('Invite sent') : t('Active')
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap',
        !active
          ? 'bg-muted text-muted-foreground'
          : invited
            ? 'bg-amber-500/10 text-amber-800 dark:text-amber-300'
            : 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300',
      )}
    >
      <span
        className={cn(
          'size-1.5 rounded-full',
          !active ? 'bg-muted-foreground' : invited ? 'bg-amber-500' : 'bg-emerald-500',
        )}
        aria-hidden
      />
      {label}
    </span>
  )
}
