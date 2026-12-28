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
import { EmptyState, ErrorState } from '@/components/page'
import { EditProjectDialog } from '@/components/project-dialogs'
import { StatusPill } from '@/components/status-pill'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api/client'
import type { ProjectDetail, TeamMember } from '@/lib/api/gen'
import {
  addProjectMemberMutation,
  getProjectOptions,
  listUsersOptions,
  removeProjectMemberMutation,
  updateProjectMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { can } from '@/lib/auth'
import { showFormError } from '@/lib/forms'
import { guardPage } from '@/lib/guards'

export const Route = createFileRoute('/_app/projects/$projectId')({
  beforeLoad: guardPage('/projects'),
  component: ProjectPage,
})

function ProjectPage() {
  const { projectId } = Route.useParams()
  const project = useQuery(getProjectOptions({ path: { project_id: projectId } }))

  return (
    <>
      <Link
        to="/projects"
        className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />
        Projects
      </Link>
      {project.isPending ? (
        <Skeleton className="h-9 w-64" />
      ) : project.isError ? (
        <ErrorState message={errorMessage(project.error)} onRetry={() => void project.refetch()} />
      ) : (
        <>
          <ProjectHeader project={project.data} />
          <TeamSection project={project.data} />
        </>
      )}
    </>
  )
}

function ProjectHeader({ project }: { project: ProjectDetail }) {
  const { user } = Route.useRouteContext()
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const update = useMutation(updateProjectMutation())

  async function setActive(isActive: boolean) {
    try {
      await update.mutateAsync({ path: { project_id: project.id }, body: { is_active: isActive } })
      await invalidate(queryClient, 'getProject', 'listProjects')
      toast.success(isActive ? 'Project reactivated.' : 'Project deactivated.')
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-2xl font-semibold tracking-tight break-words">{project.name}</h1>
          <StatusPill active={project.is_active} />
        </div>
        <p className="text-sm text-muted-foreground">
          For{' '}
          <Link
            to="/customers/$customerId"
            params={{ customerId: project.customer_id }}
            className="font-medium text-foreground hover:underline"
          >
            {project.customer_name}
          </Link>
        </p>
        {project.description && (
          <p className="max-w-prose pt-1 text-sm whitespace-pre-line">{project.description}</p>
        )}
      </div>
      {can(user, 'projects', 'update') && (
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setEditing(true)}>
            Edit
          </Button>
          {project.is_active ? (
            <Button variant="outline" onClick={() => setConfirming(true)}>
              Deactivate
            </Button>
          ) : (
            <Button
              variant="outline"
              disabled={update.isPending}
              onClick={() => void setActive(true).catch(() => {})}
            >
              Reactivate
            </Button>
          )}
        </div>
      )}
      <EditProjectDialog project={project} open={editing} onOpenChange={setEditing} />
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={`Deactivate ${project.name}?`}
        description="It is hidden from new work. Its tickets, team and history stay. You can reactivate it later."
        confirmLabel="Deactivate"
        destructive
        onConfirm={() => setActive(false)}
      />
    </div>
  )
}

function TeamSection({ project }: { project: ProjectDetail }) {
  const { user } = Route.useRouteContext()
  const queryClient = useQueryClient()
  const [adding, setAdding] = useState(false)
  const [removing, setRemoving] = useState<TeamMember | null>(null)
  const remove = useMutation(removeProjectMemberMutation())
  const canManage = can(user, 'projects', 'update')

  async function removeMember(member: TeamMember) {
    try {
      await remove.mutateAsync({ path: { project_id: project.id, user_id: member.id } })
      await invalidate(queryClient, 'getProject', 'listProjects')
      toast.success(`${member.full_name} removed from the team.`)
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <section aria-labelledby="team-heading" className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 id="team-heading" className="text-lg font-semibold">
            Team
          </h2>
          <p className="text-sm text-muted-foreground">
            Team members see and work on this project's tickets.
          </p>
        </div>
        {canManage && (
          <Button variant="outline" onClick={() => setAdding(true)}>
            <UserPlus aria-hidden />
            Add member
          </Button>
        )}
      </div>
      {project.members.length === 0 ? (
        <EmptyState
          title="Nobody on the team yet"
          description={canManage ? 'Add staff so they can work on its tickets.' : undefined}
        />
      ) : (
        <ul className="divide-y overflow-hidden rounded-xl border bg-card" aria-label="Team members">
          {project.members.map((m) => (
            <li key={m.id} className="flex items-center gap-3 p-3">
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium">{m.full_name}</p>
                <p className="truncate text-xs text-muted-foreground">
                  {m.email} · {m.role_label}
                </p>
              </div>
              {!m.is_active && <StatusPill active={false} />}
              {canManage && (
                <Button
                  variant="ghost"
                  onClick={() => setRemoving(m)}
                  aria-label={`Remove ${m.full_name} from the team`}
                >
                  Remove
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      {canManage && (
        <AddMemberDialog project={project} open={adding} onOpenChange={setAdding} />
      )}
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
        title={`Remove ${removing?.full_name ?? ''} from the team?`}
        description="They will no longer see this project's tickets. Their past work stays."
        confirmLabel="Remove"
        destructive
        onConfirm={() => (removing ? removeMember(removing) : Promise.resolve())}
      />
    </section>
  )
}

const memberSchema = z.object({ user_id: z.string().min(1, 'Choose a person.') })

function AddMemberDialog({
  project,
  open,
  onOpenChange,
}: {
  project: ProjectDetail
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
  const add = useMutation(addProjectMemberMutation())

  const onTeam = new Set(project.members.map((m) => m.id))
  const choices = [...(agents.data?.items ?? []), ...(admins.data?.items ?? [])].filter(
    (u) => !onTeam.has(u.id),
  )
  const items = Object.fromEntries(
    choices.map((u) => [u.id, `${u.full_name} (${u.role_label})`]),
  )
  const loading = agents.isPending || admins.isPending

  const submit = form.handleSubmit(async (values) => {
    try {
      await add.mutateAsync({ path: { project_id: project.id }, body: values })
      await invalidate(queryClient, 'getProject', 'listProjects')
      toast.success(`${items[values.user_id] ?? 'Member'} added to the team.`)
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
      title="Add team member"
      description="Only active Admins and Support staff can join a team."
      submitLabel="Add to team"
      pending={add.isPending}
      onSubmit={() => void submit()}
    >
      <SelectField
        control={form.control}
        name="user_id"
        label="Person"
        items={items}
        disabled={loading || choices.length === 0}
        placeholder={
          loading ? 'Loading...' : choices.length === 0 ? 'Everyone is already on the team' : 'Choose a person'
        }
      />
    </FormDialog>
  )
}
