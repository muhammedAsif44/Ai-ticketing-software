import { z } from 'zod'

/** Same rule as the API (apps/api/app/schemas/auth.py Password). */
export const newPasswordFields = z
  .object({
    password: z
      .string()
      .min(12, 'Use at least 12 characters.')
      .max(128, 'Use at most 128 characters.'),
    confirm: z.string(),
  })
  .refine((values) => values.password === values.confirm, {
    message: 'The two passwords do not match.',
    path: ['confirm'],
  })

export type NewPasswordValues = z.infer<typeof newPasswordFields>
