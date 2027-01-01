import { t } from '@/lib/i18n'
import { useRouterState } from '@tanstack/react-router'
import { ChevronRight } from 'lucide-react'
import { NotificationBell } from '@/components/notification-bell'
import { SidebarTrigger } from '@/components/ui/sidebar'
import { navTrail } from '@/lib/auth'

/**
 * Bar above every page: menu button, where you are, and notifications.
 * The account menu (theme, Sign out) is at the bottom of the left menu.
 */
export function TopBar() {
  return (
    <header className="sticky top-0 z-10 flex h-14 shrink-0 items-center gap-2 border-b bg-background/95 px-3 backdrop-blur supports-[backdrop-filter]:bg-background/80 sm:px-4">
      <SidebarTrigger className="size-9" aria-label={t('Toggle menu')} />
      <span aria-hidden className="h-5 w-px bg-border" />
      <PageTrail />
      <div className="flex-1" />
      <NotificationBell />
    </header>
  )
}

/** Where you are: "Settings > Users". On phones only the page name, to save room. */
function PageTrail() {
  const pathname = useRouterState({ select: (s) => s.location.pathname })
  const trail = navTrail(pathname)
  if (!trail) return null
  return (
    <nav aria-label={t('Breadcrumb')} className="min-w-0 ps-1">
      <ol className="flex items-center gap-1.5 text-sm">
        {trail.section && (
          <li className="hidden items-center gap-1.5 text-muted-foreground sm:flex">
            {trail.section}
            <ChevronRight className="size-3.5 rtl:rotate-180" aria-hidden />
          </li>
        )}
        <li aria-current="page" className="truncate font-medium">
          {trail.page}
        </li>
      </ol>
    </nav>
  )
}
