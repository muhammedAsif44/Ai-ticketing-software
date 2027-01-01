import { t } from '@/lib/i18n'
import { zodResolver } from '@hookform/resolvers/zod'
import { AlertCircle, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { FieldGroup } from '@/components/ui/field'
import { ApiError } from '@/lib/api/client'
import { newPasswordFields, type NewPasswordValues } from '@/lib/passwords'

/** Shared by "reset password" and "accept invite": choose a password twice. */
export function NewPasswordForm({
  submitLabel,
  onSubmit,
}: {
  submitLabel: string
  onSubmit: (password: string) => Promise<void>
}) {
  const [error, setError] = useState<string | null>(null)
  const form = useForm<NewPasswordValues>({
    resolver: zodResolver(newPasswordFields),
    defaultValues: { password: '', confirm: '' },
  })

  const submit = form.handleSubmit(async ({ password }) => {
    setError(null)
    try {
      await onSubmit(password)
    } catch (e) {
      setError(
        e instanceof ApiError && e.status === 400
          ? t('This link is invalid or has expired. Ask for a new one.')
          : t('Something went wrong. Try again.'),
      )
    }
  })

  return (
    <form onSubmit={submit} noValidate>
      <FieldGroup>
        {error && (
          <Alert variant="destructive" role="alert">
            <AlertCircle aria-hidden />
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        <FormField
          control={form.control}
          name="password"
          label={t('New password')}
          type="password"
          autoComplete="new-password"
          description={t('At least 12 characters. A short sentence works well.')}
          autoFocus
        />
        <FormField
          control={form.control}
          name="confirm"
          label={t('Repeat new password')}
          type="password"
          autoComplete="new-password"
        />
        <Button type="submit" size="lg" disabled={form.formState.isSubmitting}>
          {form.formState.isSubmitting && <Loader2 className="animate-spin" aria-hidden />}
          {submitLabel}
        </Button>
      </FieldGroup>
    </form>
  )
}
