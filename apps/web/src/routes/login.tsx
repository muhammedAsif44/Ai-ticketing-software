import { t } from '@/lib/i18n'
import { zodResolver } from '@hookform/resolvers/zod'
import { useQueryClient } from '@tanstack/react-query'
import { createFileRoute, Link, redirect, useNavigate } from '@tanstack/react-router'
import { AlertCircle, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { AuthLayout } from '@/components/auth-layout'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { FieldGroup } from '@/components/ui/field'
import { ApiError } from '@/lib/api/client'
import { login } from '@/lib/api/gen'
import { meQuery, safeRedirect } from '@/lib/auth'

const searchSchema = z.object({ redirect: z.string().optional() })

export const Route = createFileRoute('/login')({
  validateSearch: searchSchema,
  // Already signed in? Skip the form.
  beforeLoad: async ({ context, search }) => {
    const user = await context.queryClient.ensureQueryData(meQuery).catch(() => null)
    if (user) throw redirect({ href: safeRedirect(search.redirect) })
  },
  component: LoginPage,
})

const loginSchema = z.object({
  email: z.email(t('Enter a valid email address.')),
  password: z.string().min(1, t('Enter your password.')).max(128),
})
type LoginValues = z.infer<typeof loginSchema>

function LoginPage() {
  const search = Route.useSearch()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [error, setError] = useState<string | null>(null)
  const form = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  })

  const onSubmit = form.handleSubmit(async ({ email, password }) => {
    setError(null)
    try {
      const { data: user } = await login({ body: { email, password } })
      queryClient.setQueryData(meQuery.queryKey, user)
      await navigate({ href: safeRedirect(search.redirect), replace: true })
    } catch (e) {
      if (e instanceof ApiError && e.status === 429) {
        setError(t('Too many attempts. Wait a few minutes and try again.'))
      } else if (e instanceof ApiError && e.status === 401) {
        setError(t('Email or password is wrong.'))
      } else {
        setError(t('Could not sign in. Check your connection and try again.'))
      }
    }
  })

  return (
    <AuthLayout
      title={t('Sign in')}
      description={t('Use the email address your account was created with.')}
      footer={
        <Link to="/forgot-password" className="text-primary underline-offset-4 hover:underline">{t('Forgot your password?')}</Link>
      }
    >
      <form onSubmit={onSubmit} noValidate>
        <FieldGroup>
          {error && (
            <Alert variant="destructive" role="alert">
              <AlertCircle aria-hidden />
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
          <FormField
            control={form.control}
            name="email"
            label={t('Email')}
            type="email"
            autoComplete="email"
            inputMode="email"
            autoFocus
          />
          <FormField
            control={form.control}
            name="password"
            label={t('Password')}
            type="password"
            autoComplete="current-password"
          />
          <Button type="submit" size="lg" disabled={form.formState.isSubmitting}>
            {form.formState.isSubmitting && <Loader2 className="animate-spin" aria-hidden />}
            {form.formState.isSubmitting ? t('Signing in...') : t('Sign in')}
          </Button>
        </FieldGroup>
      </form>
    </AuthLayout>
  )
}
