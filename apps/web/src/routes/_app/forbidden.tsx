import { t } from '@/lib/i18n'
import { createFileRoute, Link } from '@tanstack/react-router'
import { ShieldX } from 'lucide-react'
import { buttonVariants } from '@/components/ui/button'

export const Route = createFileRoute('/_app/forbidden')({ component: ForbiddenPage })

function ForbiddenPage() {
  return (
    <div className="flex flex-col items-center gap-3 py-16 text-center">
      <ShieldX className="size-10 text-muted-foreground" aria-hidden />
      <h1 className="text-2xl font-semibold">{t('You cannot open this page')}</h1>
      <p className="max-w-sm text-muted-foreground">{t('Your role does not have access. Ask an admin if you think this is wrong.')}</p>
      <Link to="/" className={buttonVariants()}>{t('Go to dashboard')}</Link>
    </div>
  )
}
