import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { toast } from 'sonner'
import { z } from 'zod'
import { AuthLayout } from '@/components/auth-layout'
import { NewPasswordForm } from '@/components/new-password-form'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { passwordResetConfirm } from '@/lib/api/gen'

export const Route = createFileRoute('/reset-password')({
  validateSearch: z.object({ token: z.string().optional() }),
  component: ResetPasswordPage,
})

function ResetPasswordPage() {
  const { token } = Route.useSearch()
  const navigate = useNavigate()
  const footer = (
    <Link to="/forgot-password" className="text-primary underline-offset-4 hover:underline">
      Ask for a new link
    </Link>
  )

  if (!token) {
    return (
      <AuthLayout title="Link not valid" footer={footer}>
        <Alert variant="destructive">
          <AlertDescription>Open the full link from the email.</AlertDescription>
        </Alert>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title="Choose a new password" footer={footer}>
      <NewPasswordForm
        submitLabel="Save new password"
        onSubmit={async (password) => {
          await passwordResetConfirm({ body: { token, new_password: password } })
          toast.success('Password changed. Sign in with your new password.')
          await navigate({ to: '/login', replace: true })
        }}
      />
    </AuthLayout>
  )
}
