/**
 * One place for every call to the API.
 *
 * - Cookies carry the login (httpOnly, so JavaScript never sees the tokens).
 * - POST/PUT/PATCH/DELETE send the CSRF token from the readable csrf_token cookie.
 * - On 401, try one silent refresh, then repeat the request once.
 */

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

const UNSAFE_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])
// Calls that must never trigger a refresh (they are part of signing in).
const NO_REFRESH_PATHS = ['/api/auth/login', '/api/auth/refresh', '/api/auth/logout']

function readCookie(name: string): string | undefined {
  return document.cookie
    .split('; ')
    .find((part) => part.startsWith(`${name}=`))
    ?.slice(name.length + 1)
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json()
    if (body && typeof body === 'object' && 'detail' in body) {
      const detail = body.detail
      if (typeof detail === 'string') return detail
      // FastAPI validation errors: a list of { msg }.
      if (Array.isArray(detail) && detail.length > 0) {
        const first: unknown = detail[0]
        if (first && typeof first === 'object' && 'msg' in first) {
          return String(first.msg)
        }
      }
    }
  } catch {
    // not JSON
  }
  return `Request failed (${response.status})`
}

function send(path: string, init: RequestInit): Promise<Response> {
  const method = (init.method ?? 'GET').toUpperCase()
  const headers = new Headers(init.headers)
  if (init.body !== undefined) headers.set('Content-Type', 'application/json')
  if (UNSAFE_METHODS.has(method)) {
    const csrf = readCookie('csrf_token')
    if (csrf) headers.set('X-CSRF-Token', csrf)
  }
  return fetch(path, { ...init, method, headers, credentials: 'same-origin' })
}

// Several requests may get 401 at the same moment; refresh only once.
let refreshing: Promise<boolean> | null = null

export function refreshSession(): Promise<boolean> {
  refreshing ??= send('/api/auth/refresh', { method: 'POST' })
    .then((response) => response.ok)
    .catch(() => false)
    .finally(() => {
      refreshing = null
    })
  return refreshing
}

export async function api<T>(
  path: string,
  options: { method?: string; body?: unknown } = {},
): Promise<T> {
  const init: RequestInit = {
    method: options.method,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  }
  let response = await send(path, init)

  if (response.status === 401 && !NO_REFRESH_PATHS.includes(path)) {
    // Another tab may have refreshed already, so retry even if this failed.
    await refreshSession()
    response = await send(path, init)
  }
  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response))
  }
  if (response.status === 204 || response.status === 202) {
    return undefined as T
  }
  return (await response.json()) as T
}
