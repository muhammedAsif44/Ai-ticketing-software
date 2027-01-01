import { t } from '@/lib/i18n'
/**
 * How every API call travels. The generated client (src/lib/api/gen, made by
 * `pnpm client`) uses apiFetch below as its fetch, see runtime.ts.
 *
 * - Cookies carry the login (httpOnly, so JavaScript never sees the tokens).
 * - POST/PUT/PATCH/DELETE send the CSRF token from the readable CSRF cookie.
 * - On 401, try one silent refresh, then repeat the request once.
 * - A failed request throws ApiError with a message that is safe to show.
 */

export class ApiError extends Error {
  readonly status: number
  /** For 422 answers: message per field name, e.g. { email: 'Email is required.' } */
  readonly fieldErrors: Record<string, string>

  constructor(status: number, message: string, fieldErrors: Record<string, string> = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.fieldErrors = fieldErrors
  }
}

/**
 * Text to show for any error from a query or mutation. The generated types
 * describe FastAPI's error body, but apiFetch always throws ApiError instead.
 */
export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : t('Something went wrong. Try again.')
}

const UNSAFE_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])
// Calls that must never trigger a refresh (they are part of signing in).
const NO_REFRESH_PATHS = ['/api/auth/login', '/api/auth/refresh', '/api/auth/logout']
const OFFLINE_MESSAGE = t('Cannot reach the server. Check your connection and try again.')
// Must match CSRF_COOKIE in apps/api/app/routers/deps.py.
const CSRF_COOKIE = 'ticketing_csrf'

function readCookie(name: string): string | undefined {
  return document.cookie
    .split('; ')
    .find((part) => part.startsWith(`${name}=`))
    ?.slice(name.length + 1)
}

/**
 * False when this browser has no login session at all. The CSRF cookie
 * lives exactly as long as the refresh token, so without it there is nothing
 * to refresh and no reason to ask the API who we are.
 */
export function hasSession(): boolean {
  return readCookie(CSRF_COOKIE) !== undefined
}

type ValidationItem = { loc?: unknown[]; msg?: unknown }

/** Turn an error answer from FastAPI into an ApiError. */
async function toApiError(response: Response): Promise<ApiError> {
  let message = t('Request failed ({{status}})', { status: response.status })
  const fieldErrors: Record<string, string> = {}
  try {
    const body: unknown = await response.json()
    if (body && typeof body === 'object' && 'detail' in body) {
      const detail = body.detail
      if (typeof detail === 'string') {
        message = detail
      } else if (Array.isArray(detail) && detail.length > 0) {
        // Validation errors: a list of { loc, msg }. The last loc part is the field.
        for (const item of detail as ValidationItem[]) {
          const field = item.loc?.at(-1)
          if (typeof field === 'string' && typeof item.msg === 'string') {
            fieldErrors[field] ??= item.msg
          }
        }
        const first = detail[0] as ValidationItem
        if (typeof first.msg === 'string') message = first.msg
      }
    }
  } catch {
    // not JSON
  }
  return new ApiError(response.status, message, fieldErrors)
}

function withCsrf(request: Request): Request {
  if (UNSAFE_METHODS.has(request.method.toUpperCase())) {
    const csrf = readCookie(CSRF_COOKIE)
    if (csrf) request.headers.set('X-CSRF-Token', csrf)
  }
  return request
}

async function send(request: Request): Promise<Response> {
  try {
    return await fetch(withCsrf(request))
  } catch {
    throw new ApiError(0, OFFLINE_MESSAGE)
  }
}

// Several requests may get 401 at the same moment; refresh only once.
let refreshing: Promise<boolean> | null = null

export function refreshSession(): Promise<boolean> {
  refreshing ??= send(new Request('/api/auth/refresh', { method: 'POST' }))
    .then((response) => response.ok)
    .catch(() => false)
    .finally(() => {
      refreshing = null
    })
  return refreshing
}

/** The fetch the generated client uses. */
export async function apiFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const request = new Request(input, init)
  // A request body can be read only once: keep a copy for the retry.
  const retry = request.clone()
  let response = await send(request)

  const path = new URL(request.url).pathname
  if (response.status === 401 && !NO_REFRESH_PATHS.includes(path) && hasSession()) {
    // Another tab may have refreshed already, so retry even if this failed.
    // send() reads the CSRF cookie again: the refresh replaced it.
    await refreshSession()
    response = await send(retry)
  }
  if (!response.ok) throw await toApiError(response)
  return response
}
