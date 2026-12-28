import { zodResolver } from '@hookform/resolvers/zod'
import { createFileRoute, Link } from '@tanstack/react-router'
import { Loader2, MailCheck } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { AuthLayout } from '@/components/auth-layout'
import { FormField } from '@/components/form-field'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { FieldGroup } from '@/components/ui/field'
import { passwordResetRequest } from '@/lib/api/gen'

export const Route = createFileRoute('/forgot-password')({ component: ForgotPasswordPage })

const schema = z.object({ email: z.email('Enter a valid email address.') })

function ForgotPasswordPage() {
  const [sent, setSent] = useState(false)
  const [failed, setFailed] = useState(false)
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { email: '' },
  })

  const onSubmit = form.handleSubmit(async ({ email }) => {
    setFailed(false)
    try {
      await passwordResetRequest({ body: { email } })
      setSent(true)
    } catch {
      setFailed(true)
    }
  })

  const backToLogin = (
    <Link to="/login" className="text-primary underline-offset-4 hover:underline">
      Back to sign in
    </Link>
  )

  if (sent) {
    return (
      <AuthLayout title="Check your email" footer={backToLogin}>
        <Alert>
          <MailCheck aria-hidden />
          <AlertTitle>Reset link sent</AlertTitle>
          <AlertDescription>
            If {form.getValues('email')} has an account, a link is on its way. It works for 30
            minutes.
          </AlertDescription>
        </Alert>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      title="Reset your password"
      description="We will email you a link to choose a new password."
      footer={backToLogin}
    >
      <form onSubmit={onSubmit} noValidate>
        <FieldGroup>
          {failed && (
            <Alert variant="destructive" role="alert">
              <AlertDescription>Could not send the request. Try again.</AlertDescription>
            </Alert>
          )}
          <FormField
            control={form.control}
            name="email"
            label="Email"
            type="email"
            autoComplete="email"
            autoFocus
          />
          <Button type="submit" size="lg" disabled={form.formState.isSubmitting}>
            {form.formState.isSubmitting && <Loader2 className="animate-spin" aria-hidden />}
            Send reset link
          </Button>
        </FieldGroup>
      </form>
    </AuthLayout>
  )
}
