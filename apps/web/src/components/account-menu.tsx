import { t, translateName, LANGUAGES, otherLanguage, setLanguage } from '@/lib/i18n'
import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { ChevronsUpDown, Languages, LogOut, Monitor, Moon, Sun } from 'lucide-react'
import { useTheme } from 'next-themes'
import { toast } from 'sonner'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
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
import { SidebarMenu, SidebarMenuButton, SidebarMenuItem, useSidebar } from '@/components/ui/sidebar'
import { type CurrentUser, logout } from '@/lib/api/gen'
import { initials } from '@/lib/auth'

/**
 * The signed-in person, at the bottom of the left menu: name and role, and a
 * menu with the theme and Sign out. Shrunk to icons, only the avatar shows.
 */
export function AccountMenu({ user }: { user: CurrentUser }) {
  const { theme = 'system', setTheme } = useTheme()
  const { isMobile } = useSidebar()
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  async function signOut() {
    try {
      await logout()
    } catch {
      toast.error(t('Could not reach the server. You are signed out on this device.'))
    }
    queryClient.clear() // forget every cached answer from this user
    await navigate({ to: '/login', replace: true })
  }

  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <SidebarMenuButton
                size="lg"
                aria-label={t('Account menu')}
                className="data-popup-open:bg-sidebar-accent data-popup-open:text-sidebar-accent-foreground"
              />
            }
          >
            <Avatar className="size-8 rounded-lg">
              <AvatarFallback className="rounded-lg bg-sidebar-accent text-xs font-semibold text-sidebar-accent-foreground">
                {initials(user.full_name)}
              </AvatarFallback>
            </Avatar>
            <span className="grid min-w-0 flex-1 text-start leading-tight">
              <span className="truncate text-sm font-medium">{user.full_name}</span>
              <span className="truncate text-xs text-sidebar-foreground/75">{translateName(user.role_label)}</span>
            </span>
            <ChevronsUpDown className="ms-auto size-4 text-sidebar-foreground/75" aria-hidden />
          </DropdownMenuTrigger>
          <DropdownMenuContent
            side={isMobile ? 'top' : 'inline-end'}
            align="end"
            sideOffset={8}
            className="w-64"
          >
            <DropdownMenuGroup>
              <DropdownMenuLabel className="font-normal">
                <div className="truncate text-sm font-medium text-foreground">{user.full_name}</div>
                <div className="truncate text-xs text-muted-foreground">{user.email}</div>
              </DropdownMenuLabel>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuGroup>
              <DropdownMenuLabel>{t('Theme')}</DropdownMenuLabel>
              <DropdownMenuRadioGroup value={theme} onValueChange={(value) => setTheme(String(value))}>
                <DropdownMenuRadioItem value="light">
                  <Sun aria-hidden />{' '}{t('Light')}</DropdownMenuRadioItem>
                <DropdownMenuRadioItem value="dark">
                  <Moon aria-hidden />{' '}{t('Dark')}</DropdownMenuRadioItem>
                <DropdownMenuRadioItem value="system">
                  <Monitor aria-hidden />{' '}{t('System')}</DropdownMenuRadioItem>
              </DropdownMenuRadioGroup>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
            <DropdownMenuItem lang={otherLanguage} onClick={() => setLanguage(otherLanguage)}>
              <Languages aria-hidden /> {LANGUAGES[otherLanguage]}
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => void signOut()}>
              <LogOut aria-hidden />{' '}{t('Sign out')}</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </SidebarMenuItem>
    </SidebarMenu>
  )
}
