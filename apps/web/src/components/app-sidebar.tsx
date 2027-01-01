import { Collapsible } from '@base-ui/react/collapsible'
import { Link, useRouterState } from '@tanstack/react-router'
import { ChevronRight } from 'lucide-react'
import { useState } from 'react'
import { AccountMenu } from '@/components/account-menu'
import { Logo } from '@/components/brand'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuLinkItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSub,
  SidebarMenuSubButton,
  SidebarMenuSubItem,
  SidebarRail,
  useSidebar,
} from '@/components/ui/sidebar'
import type { CurrentUser } from '@/lib/api/gen'
import { direction, t } from '@/lib/i18n'
import { isActivePath, isNavGroup, type NavGroup, type NavLink, navFor } from '@/lib/auth'

// Active row: green icon. Same height for every row so the menu lines up.
const ROW = 'h-9 data-active:[&>svg]:text-sidebar-primary'

/**
 * Left menu, in labelled sections (Workspace, Administration). Shows only the
 * pages this user's role may open. Groups such as Organisation, Users & access
 * and Settings open and close; the one holding the current page
 * opens by itself. When the menu is shrunk to icons, a section shows its
 * pages in a small pop-out menu instead. The signed-in account sits at the
 * bottom.
 */
export function AppSidebar({ user }: { user: CurrentUser }) {
  const pathname = useRouterState({ select: (s) => s.location.pathname })
  const closeOnPhone = useCloseOnPhone()
  const sections = navFor(user)

  return (
    <Sidebar collapsible="icon" side={direction === 'rtl' ? 'right' : 'left'}>
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" render={<Link to="/" onClick={closeOnPhone} />}>
              <Logo className="group-data-[collapsible=icon]:hidden" />
              <Logo compact className="hidden group-data-[collapsible=icon]:block" />
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent>
        <nav aria-label={t('Main')} className="flex flex-col">
          {sections.map((section) => (
            <SidebarGroup key={section.id} role="group" aria-labelledby={`nav-${section.id}`}>
              <SidebarGroupLabel id={`nav-${section.id}`} className="text-sidebar-foreground/60">
                {section.label}
              </SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu className="gap-0.5">
                  {section.entries.map((entry) =>
                    isNavGroup(entry) ? (
                      <NavSection key={entry.id} group={entry} pathname={pathname} />
                    ) : (
                      <NavRow key={entry.to} link={entry} pathname={pathname} />
                    ),
                  )}
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          ))}
        </nav>
      </SidebarContent>
      {/* Bottom of the menu: who is signed in, theme and Sign out. */}
      <SidebarFooter className="border-t border-sidebar-border">
        <AccountMenu user={user} />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}

/** On phones the menu is a sheet over the page: close it after choosing a page. */
function useCloseOnPhone() {
  const { isMobile, setOpenMobile } = useSidebar()
  return () => {
    if (isMobile) setOpenMobile(false)
  }
}

function NavRow({ link, pathname }: { link: NavLink; pathname: string }) {
  const closeOnPhone = useCloseOnPhone()
  const active = isActivePath(pathname, link.to)
  return (
    <SidebarMenuItem>
      <SidebarMenuButton
        isActive={active}
        tooltip={link.label}
        className={ROW}
        render={
          <Link to={link.to} aria-current={active ? 'page' : undefined} onClick={closeOnPhone} />
        }
      >
        <link.icon aria-hidden />
        <span>{link.label}</span>
      </SidebarMenuButton>
    </SidebarMenuItem>
  )
}

function NavSection({ group, pathname }: { group: NavGroup; pathname: string }) {
  const { state, isMobile } = useSidebar()
  const closeOnPhone = useCloseOnPhone()
  const holdsCurrentPage = group.children.some((child) => isActivePath(pathname, child.to))
  const [open, setOpen] = useSectionOpen(group.id, holdsCurrentPage)

  if (state === 'collapsed' && !isMobile) {
    return <IconSection group={group} pathname={pathname} active={holdsCurrentPage} />
  }

  return (
    <Collapsible.Root open={open} onOpenChange={setOpen} render={<SidebarMenuItem />}>
      <Collapsible.Trigger
        // Closed with the current page inside: highlight the section so you still see where you are.
        render={<SidebarMenuButton isActive={holdsCurrentPage && !open} className={ROW} />}
      >
        <group.icon aria-hidden />
        <span className="truncate">{group.label}</span>
        <ChevronRight
          aria-hidden
          className="ms-auto transition-transform duration-200 group-data-panel-open/menu-button:rotate-90 motion-reduce:transition-none"
        />
      </Collapsible.Trigger>
      <Collapsible.Panel className="h-(--collapsible-panel-height) overflow-hidden transition-[height] duration-200 ease-out data-ending-style:h-0 data-starting-style:h-0 motion-reduce:transition-none">
        <SidebarMenuSub className="mt-0.5">
          {group.children.map((child) => {
            const active = isActivePath(pathname, child.to)
            return (
              <SidebarMenuSubItem key={child.to}>
                <SidebarMenuSubButton
                  isActive={active}
                  className="h-8"
                  render={
                    <Link
                      to={child.to}
                      aria-current={active ? 'page' : undefined}
                      onClick={closeOnPhone}
                    />
                  }
                >
                  <span>{child.label}</span>
                </SidebarMenuSubButton>
              </SidebarMenuSubItem>
            )
          })}
        </SidebarMenuSub>
      </Collapsible.Panel>
    </Collapsible.Root>
  )
}

/** A section while the menu is shrunk to icons: its pages open in a pop-out to the right. */
function IconSection({
  group,
  pathname,
  active,
}: {
  group: NavGroup
  pathname: string
  active: boolean
}) {
  return (
    <SidebarMenuItem>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={<SidebarMenuButton isActive={active} className={ROW} aria-label={group.label} />}
        >
          <group.icon aria-hidden />
          <span>{group.label}</span>
        </DropdownMenuTrigger>
        <DropdownMenuContent side="inline-end" align="start" sideOffset={10} className="w-auto min-w-48">
          <DropdownMenuGroup>
            <DropdownMenuLabel>{group.label}</DropdownMenuLabel>
            {group.children.map((child) => {
              const current = isActivePath(pathname, child.to)
              return (
                <DropdownMenuLinkItem
                  key={child.to}
                  className="data-[current]:font-medium"
                  data-current={current || undefined}
                  render={<Link to={child.to} aria-current={current ? 'page' : undefined} />}
                >
                  <child.icon aria-hidden />
                  {child.label}
                </DropdownMenuLinkItem>
              )
            })}
          </DropdownMenuGroup>
        </DropdownMenuContent>
      </DropdownMenu>
    </SidebarMenuItem>
  )
}

const SECTION_KEY = 'ticketing.menu.'

function readSection(id: string): boolean | null {
  try {
    const value = localStorage.getItem(SECTION_KEY + id)
    return value === null ? null : value === 'open'
  } catch {
    return null // storage blocked (private mode): fall back to the default
  }
}

function saveSection(id: string, open: boolean) {
  try {
    localStorage.setItem(SECTION_KEY + id, open ? 'open' : 'closed')
  } catch {
    // not saved; the section still opens and closes
  }
}

/**
 * Open or closed, remembered on this browser. Sections start open. Going to a
 * page inside a closed section opens it again.
 */
function useSectionOpen(id: string, holdsCurrentPage: boolean) {
  const [open, setOpenState] = useState(() => holdsCurrentPage || (readSection(id) ?? true))
  const [held, setHeld] = useState(holdsCurrentPage)
  if (held !== holdsCurrentPage) {
    // Adjusting state while rendering (React's pattern for "when a prop changes").
    setHeld(holdsCurrentPage)
    if (holdsCurrentPage && !open) setOpenState(true)
  }
  const setOpen = (next: boolean) => {
    setOpenState(next)
    saveSection(id, next)
  }
  return [open, setOpen] as const
}
