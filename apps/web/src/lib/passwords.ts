import { t } from '@/lib/i18n'
import { z } from 'zod'

/** Same rule as the API (apps/api/app/schemas/auth.py Password). */
export const newPasswordFields = z
  .object({
    password: z
      .string()
      .min(12, t('Use at least 12 characters.'))
      .max(128, t('Use at most 128 characters.')),
    confirm: z.string(),
  })
  .refine((values) => values.password === values.confirm, {
    message: t('The two passwords do not match.'),
    path: ['confirm'],
  })

export type NewPasswordValues = z.infer<typeof newPasswordFields>
