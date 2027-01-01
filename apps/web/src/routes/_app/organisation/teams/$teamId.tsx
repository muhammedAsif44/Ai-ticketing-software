import { t, translateName } from '@/lib/i18n'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, Link } from '@tanstack/react-router'
import { ArrowLeft, UserPlus } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { FormDialog } from '@/components/form-dialog'
import { SelectField } from '@/components/form-field'
import { EmptyState, ErrorState, PageHeader } from '@/components/page'
import { StatusPill } from '@/components/status-pill'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api/client'
import type { TeamDetail, TeamMemberOut } from '@/lib/api/gen'
import {
  addTeamMemberMutation,
  getTeamOptions,
  listUsersOptions,
  removeTeamMemberMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { can } from '@/lib/auth'
import { showFormError } from '@/lib/forms'
import { guardPage } from '@/lib/guards'
import { ORGANISATION_QUERIES } from '@/lib/organisation'

export const Route = createFileRoute('/_app/organisation/teams/$teamId')({
  beforeLoad: guardPage('/organisation/teams'),
  component: TeamPage,
})

function TeamPage() {
  const { teamId } = Route.useParams()
  const team = useQuery(getTeamOptions({ path: { team_id: teamId } }))

  return (
    <>
      <Link
        to="/organisation/teams"
        className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />{t('Teams')}</Link>
      {team.isPending ? (
        <div className="space-y-4" aria-busy="true" aria-label={t('Loading')}>
          <Skeleton className="h-9 w-64" />
          <Skeleton className="h-40 w-full" />
        </div>
      ) : team.isError ? (
        <ErrorState message={errorMessage(team.error)} onRetry={() => void team.refetch()} />
      ) : (
        <>
          <PageHeader
            title={team.data.name}
            description={team.data.description || undefined}
            actions={!team.data.is_active && <StatusPill active={false} />}
          />
          <MembersSection team={team.data} />
        </>
      )}
    </>
  )
}

function MembersSection({ team }: { team: TeamDetail }) {
  const { user } = Route.useRouteContext()
  const queryClient = useQueryClient()
  const [adding, setAdding] = useState(false)
  const [removing, setRemoving] = useState<TeamMemberOut | null>(null)
  const remove = useMutation(removeTeamMemberMutation())
  const canManage = can(user, 'organisation', 'update')

  async function removeMember(member: TeamMemberOut) {
    try {
      await remove.mutateAsync({ path: { team_id: team.id, user_id: member.id } })
      await invalidate(queryClient, ...ORGANISATION_QUERIES)
      toast.success(t('{{name}} removed from the team.', { name: member.full_name }))
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <section aria-labelledby="members-heading" className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 id="members-heading" className="text-lg font-semibold">{t('Members')}</h2>
          <p className="text-sm text-muted-foreground">{t("Members see and work on this team's tickets.")}</p>
        </div>
        {canManage && (
          <Button variant="outline" onClick={() => setAdding(true)}>
            <UserPlus aria-hidden />{t('Add member')}</Button>
        )}
      </div>
      {team.members.length === 0 ? (
        <EmptyState
          title={t('Nobody on the team yet')}
          description={canManage ? t('Add staff so they can work on its tickets.') : undefined}
        />
      ) : (
        <ul className="divide-y overflow-hidden rounded-xl border bg-card" aria-label={t('Team members')}>
          {team.members.map((m) => (
            <li key={m.id} className="flex items-center gap-3 p-3">
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium">{m.full_name}</p>
                <p className="truncate text-xs text-muted-foreground">
                  {m.email} · {translateName(m.role_label)}
                </p>
              </div>
              {!m.is_active && <StatusPill active={false} />}
              {canManage && (
                <Button
                  variant="ghost"
                  onClick={() => setRemoving(m)}
                  aria-label={t('Remove {{name}} from the team', { name: m.full_name })}
                >{t('Remove')}</Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {canManage && (
        <AddMemberDialog team={team} open={adding} onOpenChange={setAdding} />
      )}
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
        title={t('Remove {{name}} from the team?', { name: removing?.full_name ?? '' })}
        description={t("They will no longer see this team's tickets. Their past work stays.")}
        confirmLabel={t('Remove')}
        destructive
        onConfirm={() => (removing ? removeMember(removing) : Promise.resolve())}
      />
    </section>
  )
}

const memberSchema = z.object({ user_id: z.string().min(1, t('Choose a person.')) })

function AddMemberDialog({
  team,
  open,
  onOpenChange,
}: {
  team: TeamDetail
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  // Active staff only. 100 per role is the API's page limit.
  const agents = useQuery({
    ...listUsersOptions({ query: { role: 'AGENT', status: 'active', page_size: 100 } }),
    enabled: open,
  })
  const admins = useQuery({
    ...listUsersOptions({ query: { role: 'ADMIN', status: 'active', page_size: 100 } }),
    enabled: open,
  })
  const form = useForm<z.infer<typeof memberSchema>>({
    resolver: zodResolver(memberSchema),
    defaultValues: { user_id: '' },
  })
  const add = useMutation(addTeamMemberMutation())

  const onTeam = new Set(team.members.map((m) => m.id))
  const choices = [...(agents.data?.items ?? []), ...(admins.data?.items ?? [])].filter(
    (u) => !onTeam.has(u.id),
  )
  const items = Object.fromEntries(
    choices.map((u) => [u.id, `${u.full_name} (${translateName(u.role_label)})`]),
  )
  const loading = agents.isPending || admins.isPending

  const submit = form.handleSubmit(async (values) => {
    try {
      await add.mutateAsync({ path: { team_id: team.id }, body: values })
      await invalidate(queryClient, ...ORGANISATION_QUERIES)
      toast.success(t('{{name}} added to the team.', { name: items[values.user_id] ?? t('Member') }))
      form.reset()
      onOpenChange(false)
    } catch (error) {
      showFormError(form, error, 'user_id')
    }
  })

  return (
    <FormDialog
      open={open}
      onOpenChange={(next) => {
        onOpenChange(next)
        if (!next) form.reset()
      }}
      title={t('Add team member')}
      description={t('Only active staff can join a team.')}
      submitLabel={t('Add to team')}
      pending={add.isPending}
      onSubmit={() => void submit()}
    >
      <SelectField
        control={form.control}
        name="user_id"
        label={t('Person')}
        items={items}
        disabled={loading || choices.length === 0}
        placeholder={
          loading ? t('Loading...') : choices.length === 0 ? t('Everyone is already on the team') : t('Choose a person')
        }
      />
    </FormDialog>
  )
}
