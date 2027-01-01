import { DirectionProvider } from '@base-ui/react/direction-provider'
import { QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createRouter, RouterProvider } from '@tanstack/react-router'
import { ThemeProvider } from 'next-themes'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { ApiError } from './lib/api/client'
import { direction } from './lib/i18n'
import { initMonitoring } from './lib/monitoring'
import { routeTree } from './routeTree.gen'

const queryClient = new QueryClient({
  // Session ended while using the app (logout elsewhere, password reset,
  // account disabled): go to sign-in and come back here afterwards.
  queryCache: new QueryCache({
    onError: (error, query) => {
      // The 'me' query is handled by the route guards (_app.tsx, login.tsx).
      if (query.queryKey[0] === 'me') return
      if (error instanceof ApiError && error.status === 401) {
        const here = router.state.location.href
        if (!router.state.location.pathname.startsWith('/login')) {
          queryClient.clear()
          void router.navigate({ to: '/login', search: { redirect: here } })
        }
      }
    },
  }),
  defaultOptions: {
    queries: {
      // A 4xx answer will not fix itself; retry only other failures, once.
      retry: (count, error) =>
        count < 1 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
    },
  },
})

const router = createRouter({
  routeTree,
  context: { queryClient },
  defaultPreload: 'intent',
  scrollRestoration: true,
})

// Gives every <Link to="..."> type checking against the real routes.
declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}

const rootOptions = await initMonitoring()

createRoot(document.getElementById('root')!, rootOptions).render(
  <StrictMode>
    {/* next-themes also draws a <script> meant for server rendering. In this browser-only
        app React never runs it and logs an error; marking it as data silences that.
        index.html applies the saved theme before the first paint instead. */}
    <ThemeProvider
      attribute="class"
      defaultTheme="light"
      enableSystem
      disableTransitionOnChange
      scriptProps={{ type: 'application/json' }}
    >
      <DirectionProvider direction={direction}>
        <QueryClientProvider client={queryClient}>
          <RouterProvider router={router} />
        </QueryClientProvider>
      </DirectionProvider>
    </ThemeProvider>
  </StrictMode>,
)
