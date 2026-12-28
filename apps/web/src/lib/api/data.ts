import { api } from './client'
import type { Role } from './auth'

/** apps/api/app/schemas/ticket.py TicketSummary */
export type TicketSummary = {
  id: string
  number: string
  title: string
  status: 'NEW' | 'ASSIGNED' | 'IN_PROGRESS' | 'WAITING_CUSTOMER' | 'RESOLVED' | 'CLOSED'
  priority: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW'
  project_id: string
  due_at: string | null
  created_at: string
}

/** apps/api/app/schemas/user.py UserListItem */
export type UserListItem = {
  id: string
  email: string
  full_name: string
  role: Role
  is_active: boolean
  last_login_at: string | null
}

export const dataApi = {
  tickets: () => api<TicketSummary[]>('/api/tickets'),
  users: () => api<UserListItem[]>('/api/users'),
}
