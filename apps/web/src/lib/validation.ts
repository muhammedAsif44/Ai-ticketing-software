import { t } from '@/lib/i18n'
import { z } from 'zod'

// Same limits as the API (apps/api/app/schemas). The API checks again.
export const nameField = z.string().trim().min(1, t('Name is required.')).max(200, t('Name must be at most 200 characters.'))
export const arabicNameField = z
  .string()
  .trim()
  .min(1, t('Arabic name is required.'))
  .max(200, t('Name must be at most 200 characters.'))
export const fullNameField = z
  .string()
  .trim()
  .min(1, t('Full name is required.'))
  .max(200, t('Full name must be at most 200 characters.'))
export const emailField = z.string().trim().min(1, t('Email is required.')).pipe(z.email(t('Enter a valid email address.')))
export const optionalText = (max: number, label: string) =>
  z.string().trim().max(max, t('{{label}} must be at most {{max}} characters.', { label, max }))

/** "" becomes null, for optional text the API stores as empty. */
export function orNull(value: string): string | null {
  return value.trim() === '' ? null : value.trim()
}

export const ticketTitleField = z
  .string()
  .trim()
  .min(1, t('Title is required.'))
  .max(200, t('Title must be at most 200 characters.'))
export const ticketDescriptionField = z
  .string()
  .trim()
  .min(1, t('Description is required.'))
  .max(20000, t('Description must be at most 20,000 characters.'))
