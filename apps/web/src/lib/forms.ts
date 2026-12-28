import type { FieldPath, FieldValues, UseFormReturn } from 'react-hook-form'
import { toast } from 'sonner'
import { ApiError, errorMessage } from './api/client'

/**
 * Show an API error on the form. Field errors (422) go under their fields; a
 * duplicate (409) goes under `conflictField` (for example the email field).
 * Anything else becomes a toast.
 */
export function showFormError<T extends FieldValues>(
  form: UseFormReturn<T>,
  error: unknown,
  conflictField?: FieldPath<T>,
): void {
  if (error instanceof ApiError) {
    const fields = Object.entries(error.fieldErrors)
    const known = fields.filter(([name]) => name in form.getValues())
    if (known.length > 0) {
      for (const [name, message] of known) {
        form.setError(name as FieldPath<T>, { message }, { shouldFocus: true })
      }
      return
    }
    if (error.status === 409 && conflictField) {
      form.setError(conflictField, { message: error.message }, { shouldFocus: true })
      return
    }
  }
  toast.error(errorMessage(error))
}
