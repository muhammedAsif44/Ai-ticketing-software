import { useQueryClient } from '@tanstack/react-query'
import { useNavigate, useRouterState } from '@tanstack/react-router'
import { ChevronRight, LogOut, Monitor, Moon, Sun } from 'lucide-react'
import { useTheme } from 'next-themes'
import { toast } from 'sonner'
import { NotificationBell } from '@/components/notification-bell'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { SidebarTrigger } from '@/components/ui/sidebar'
import { type CurrentUser, logout } from '@/lib/api/gen'
import { initials, navTrail } from '@/lib/auth'

export function TopBar({ user }: { user: CurrentUser }) {
  const { theme = 'system', setTheme } = useTheme()
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  async function signOut() {
    try {
      await logout()
    } catch {
      toast.error('Could not reach the server. You are signed out on this device.')
    }
    queryClient.clear() // forget every cached answer from this user
    await navigate({ to: '/login', replace: true })
  }

  return (
    <header className="sticky top-0 z-10 flex h-14 shrink-0 items-center gap-2 border-b bg-background/95 px-3 backdrop-blur supports-[backdrop-filter]:bg-background/80 sm:px-4">
      <SidebarTrigger className="size-9" aria-label="Toggle menu" />
      <span aria-hidden className="h-5 w-px bg-border" />
      <PageTrail />
      <div className="flex-1" />
      <NotificationBell />
      <DropdownMenu>
        <DropdownMenuTrigger
          render={
            <Button variant="ghost" className="h-10 gap-2 px-2" aria-label="Account menu" />
          }
        >
          <Avatar className="size-8">
            <AvatarFallback>{initials(user.full_name)}</AvatarFallback>
          </Avatar>
          <span className="hidden flex-col items-start text-left leading-tight sm:flex">
            <span className="text-sm font-medium">{user.full_name}</span>
            <span className="text-xs text-muted-foreground">{user.role_label}</span>
          </span>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-60">
          <DropdownMenuGroup>
            <DropdownMenuLabel className="font-normal">
              <div className="text-sm font-medium">{user.full_name}</div>
              <div className="truncate text-xs text-muted-foreground">{user.email}</div>
            </DropdownMenuLabel>
          </DropdownMenuGroup>
          <DropdownMenuSeparator />
          <DropdownMenuGroup>
            <DropdownMenuLabel>Theme</DropdownMenuLabel>
            <DropdownMenuRadioGroup value={theme} onValueChange={(value) => setTheme(String(value))}>
              <DropdownMenuRadioItem value="light">
                <Sun aria-hidden /> Light
              </DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="dark">
                <Moon aria-hidden /> Dark
              </DropdownMenuRadioItem>
              <DropdownMenuRadioItem value="system">
                <Monitor aria-hidden /> System
              </DropdownMenuRadioItem>
            </DropdownMenuRadioGroup>
          </DropdownMenuGroup>
          <DropdownMenuSeparator />
          <DropdownMenuItem onClick={() => void signOut()}>
            <LogOut aria-hidden /> Sign out
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </header>
  )
}

/** Where you are: "Settings > Users". On phones only the page name, to save room. */
function PageTrail() {
  const pathname = useRouterState({ select: (s) => s.location.pathname })
  const trail = navTrail(pathname)
  if (!trail) return null
  return (
    <nav aria-label="Breadcrumb" className="min-w-0 pl-1">
      <ol className="flex items-center gap-1.5 text-sm">
        {trail.section && (
          <li className="hidden items-center gap-1.5 text-muted-foreground sm:flex">
            {trail.section}
            <ChevronRight className="size-3.5" aria-hidden />
          </li>
        )}
        <li aria-current="page" className="truncate font-medium">
          {trail.page}
        </li>
      </ol>
    </nav>
  )
}
