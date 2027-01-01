import { t } from '@/lib/i18n'
import { createFileRoute, Outlet, redirect } from '@tanstack/react-router'
import { useState } from 'react'
import { AppSidebar } from '@/components/app-sidebar'
import { TopBar } from '@/components/top-bar'
import { SidebarInset, SidebarProvider } from '@/components/ui/sidebar'
import { ApiError } from '@/lib/api/client'
import { meQuery } from '@/lib/auth'

/**
 * Layout for every signed-in page (the "_" means it adds nothing to the URL).
 * Not signed in -> /login, then back here after signing in.
 */
export const Route = createFileRoute('/_app')({
  beforeLoad: async ({ context, location }) => {
    try {
      const user = await context.queryClient.ensureQueryData(meQuery)
      return { user }
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        throw redirect({ to: '/login', search: { redirect: location.href } })
      }
      throw error
    }
  },
  component: AppLayout,
})

// Kept in localStorage (per site and port), not a cookie: cookies are shared
// by every app on localhost.
const SIDEBAR_KEY = 'ticketing.sidebar'

function readSidebarOpen(): boolean {
  try {
    return localStorage.getItem(SIDEBAR_KEY) !== 'collapsed'
  } catch {
    return true
  }
}

function AppLayout() {
  const { user } = Route.useRouteContext()
  const [sidebarOpen, setSidebarOpen] = useState(readSidebarOpen)
  const changeSidebar = (open: boolean) => {
    setSidebarOpen(open)
    try {
      localStorage.setItem(SIDEBAR_KEY, open ? 'expanded' : 'collapsed')
    } catch {
      // not remembered; the menu still works
    }
  }
  return (
    <SidebarProvider open={sidebarOpen} onOpenChange={changeSidebar}>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:start-2 focus:z-50 focus:rounded-md focus:bg-background focus:px-3 focus:py-2"
      >{t('Skip to content')}</a>
      <AppSidebar user={user} />
      <SidebarInset className="bg-canvas">
        <TopBar />
        {/* Full width: pages use the whole screen next to the menu. */}
        <main id="main" className="flex w-full min-w-0 flex-1 flex-col gap-6 p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </SidebarInset>
    </SidebarProvider>
  )
}
