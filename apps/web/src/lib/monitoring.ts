/**
 * Sentry error alerts for the web app. Off unless VITE_SENTRY_DSN is set at
 * build time, and then the library is not even downloaded.
 *
 * Nothing personal is collected. Query strings are cut from every address:
 * invite and password reset links carry their token there.
 */
import type { RootOptions } from 'react-dom/client'

const dsn: string | undefined = import.meta.env.VITE_SENTRY_DSN

export const withoutQuery = (url: string) => url.split(/[?#]/)[0]

export async function initMonitoring(): Promise<RootOptions> {
  if (!dsn) return {}
  const Sentry = await import('@sentry/react')
  Sentry.init({
    dsn,
    environment: import.meta.env.MODE,
    dataCollection: {
      userInfo: false,
      cookies: false,
      httpHeaders: false,
      httpBodies: [],
      urlQueryParams: false,
      stackFrameVariables: false,
    },
    beforeSend(event) {
      if (event.request?.url) event.request.url = withoutQuery(event.request.url)
      return event
    },
    beforeBreadcrumb(crumb) {
      // Console lines may quote ticket text.
      if (crumb.category === 'console') return null
      for (const key of ['url', 'from', 'to']) {
        const value: unknown = crumb.data?.[key]
        if (crumb.data && typeof value === 'string') crumb.data[key] = withoutQuery(value)
      }
      return crumb
    },
  })
  // React reports render errors here; keep showing them in the console too.
  const report = Sentry.reactErrorHandler((error) => console.error(error))
  return { onUncaughtError: report, onCaughtError: report, onRecoverableError: report }
}
