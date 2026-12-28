import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { toast } from 'sonner'
import { z } from 'zod'
import { AuthLayout } from '@/components/auth-layout'
import { NewPasswordForm } from '@/components/new-password-form'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { inviteAccept } from '@/lib/api/gen'

export const Route = createFileRoute('/accept-invite')({
  validateSearch: z.object({ token: z.string().optional() }),
  component: AcceptInvitePage,
})

function AcceptInvitePage() {
  const { token } = Route.useSearch()
  const navigate = useNavigate()

  if (!token) {
    return (
      <AuthLayout title="Link not valid">
        <Alert variant="destructive">
          <AlertDescription>
            Open the full link from your invite email, or ask your admin to send a new invite.
          </AlertDescription>
        </Alert>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title="Welcome" description="Choose a password to finish setting up your account.">
      <NewPasswordForm
        submitLabel="Create account"
        onSubmit={async (password) => {
          await inviteAccept({ body: { token, password } })
          toast.success('Account ready. Sign in with your new password.')
          await navigate({ to: '/login', replace: true })
        }}
      />
    </AuthLayout>
  )
}
