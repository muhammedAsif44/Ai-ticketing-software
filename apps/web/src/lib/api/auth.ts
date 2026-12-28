import { api } from './client'

export type Role = 'ADMIN' | 'AGENT' | 'CUSTOMER'

/** Same shape as CurrentUser in apps/api/app/schemas/auth.py. */
export type CurrentUser = {
  id: string
  email: string
  full_name: string
  role: Role
  customer_id: string | null
}

export const authApi = {
  me: () => api<CurrentUser>('/api/auth/me'),
  login: (email: string, password: string) =>
    api<CurrentUser>('/api/auth/login', { method: 'POST', body: { email, password } }),
  logout: () => api<void>('/api/auth/logout', { method: 'POST' }),
  requestPasswordReset: (email: string) =>
    api<void>('/api/auth/password-reset/request', { method: 'POST', body: { email } }),
  confirmPasswordReset: (token: string, newPassword: string) =>
    api<void>('/api/auth/password-reset/confirm', {
      method: 'POST',
      body: { token, new_password: newPassword },
    }),
  acceptInvite: (token: string, password: string) =>
    api<void>('/api/auth/invite/accept', { method: 'POST', body: { token, password } }),
}
