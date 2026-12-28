import { z } from 'zod'

// Same limits as the API (apps/api/app/schemas). The API checks again.
export const nameField = z.string().trim().min(1, 'Name is required.').max(200, 'Name must be at most 200 characters.')
export const fullNameField = z
  .string()
  .trim()
  .min(1, 'Full name is required.')
  .max(200, 'Full name must be at most 200 characters.')
export const emailField = z.string().trim().min(1, 'Email is required.').pipe(z.email('Enter a valid email address.'))
export const optionalText = (max: number, label: string) =>
  z.string().trim().max(max, `${label} must be at most ${max} characters.`)

/** "" becomes null, for optional text the API stores as empty. */
export function orNull(value: string): string | null {
  return value.trim() === '' ? null : value.trim()
}

export const ticketTitleField = z
  .string()
  .trim()
  .min(1, 'Title is required.')
  .max(200, 'Title must be at most 200 characters.')
export const ticketDescriptionField = z
  .string()
  .trim()
  .min(1, 'Description is required.')
  .max(20000, 'Description must be at most 20,000 characters.')
