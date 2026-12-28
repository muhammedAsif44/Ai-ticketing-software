import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { Lock, Plus } from 'lucide-react'
import { useState } from 'react'
import { useController, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { FormDialog } from '@/components/form-dialog'
import { FormField, SelectField } from '@/components/form-field'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { RowActions } from '@/components/row-actions'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { FieldError } from '@/components/ui/field'
import { errorMessage } from '@/lib/api/client'
import type { ModuleOut, RoleOut, TicketScope } from '@/lib/api/gen'
import {
  createRoleMutation,
  deleteRoleMutation,
  listRolesOptions,
  updateRoleMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { type Action, can } from '@/lib/auth'
import { showFormError } from '@/lib/forms'
import { guardPage } from '@/lib/guards'

export const Route = createFileRoute('/_app/settings/roles')({
  beforeLoad: guardPage('/settings/roles'),
  component: RolesPage,
})

const ACTIONS = ['read', 'create', 'update', 'delete'] as const
const SCOPES: Record<TicketScope, string> = {
  TEAM: 'Only projects they are on',
  ALL: 'Every project',
}
type Rights = Record<string, Action[]>

function scopeText(role: RoleOut): string {
  return role.ticket_scope ? SCOPES[role.ticket_scope] : 'Their own company'
}

function peopleText(count: number): string {
  if (count === 0) return 'Nobody has it yet'
  return count === 1 ? '1 person' : `${count} people`
}

/** Area names this role has any right in, e.g. "Tickets, Customers". */
function areasText(role: RoleOut, modules: ModuleOut[]): string {
  const areas = modules.filter((m) => (role.permissions[m.key]?.length ?? 0) > 0).map((m) => m.label)
  return areas.length > 0 ? areas.join(', ') : 'No rights'
}

type Editing = { mode: 'create'; from?: RoleOut } | { mode: 'edit'; role: RoleOut }

function RolesPage() {
  const { user: me } = Route.useRouteContext()
  const queryClient = useQueryClient()
  const roles = useQuery(listRolesOptions())
  const remove = useMutation(deleteRoleMutation())
  const [editing, setEditing] = useState<Editing | null>(null)
  const [viewing, setViewing] = useState<RoleOut | null>(null)
  const [deleting, setDeleting] = useState<RoleOut | null>(null)
  const canCreate = can(me, 'roles', 'create')

  async function deleteRole(role: RoleOut) {
    if (!role.id) return
    try {
      await remove.mutateAsync({ path: { role_id: role.id } })
      await invalidate(queryClient, 'listRoles', 'listRoleOptions')
      toast.success(`${role.name} deleted.`)
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <>
      <PageHeader
        title="Roles"
        description="What each kind of account may do. Built-in roles cannot change; make a copy to start a new one."
        actions={
          canCreate && (
            <Button onClick={() => setEditing({ mode: 'create' })}>
              <Plus aria-hidden />
              New role
            </Button>
          )
        }
      />
      {roles.isPending ? (
        <ListSkeleton />
      ) : roles.isError ? (
        <ErrorState message={errorMessage(roles.error)} onRetry={() => void roles.refetch()} />
      ) : roles.data.roles.length === 0 ? (
        <EmptyState title="No roles" />
      ) : (
        <ul className="divide-y overflow-hidden rounded-xl border bg-card" aria-label="Roles">
          {roles.data.roles.map((role) => {
            const builtIn = role.kind !== 'custom'
            // Role names are unique, so this is the signed-in person's own role.
            const mine = role.kind === 'custom' && role.name === me.role_label
            const actions = builtIn
              ? [{ label: 'View rights', onSelect: () => setViewing(role) }]
              : [
                  ...(can(me, 'roles', 'update') && !mine
                    ? [{ label: 'Edit', onSelect: () => setEditing({ mode: 'edit', role }) }]
                    : [{ label: 'View rights', onSelect: () => setViewing(role) }]),
                ]
            if (canCreate) {
              actions.push({ label: 'Make a copy', onSelect: () => setEditing({ mode: 'create', from: role }) })
            }
            const deleteAction =
              !builtIn && !mine && can(me, 'roles', 'delete')
                ? [{ label: 'Delete', destructive: true, onSelect: () => setDeleting(role) }]
                : []
            return (
              <li key={role.id ?? role.kind} className="flex items-start gap-3 p-4">
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-medium">{role.name}</p>
                    {builtIn && (
                      <Badge variant="secondary">
                        <Lock aria-hidden />
                        Built-in
                      </Badge>
                    )}
                    {mine && <Badge variant="outline">Your role</Badge>}
                  </div>
                  {role.description && <p className="text-sm text-muted-foreground">{role.description}</p>}
                  <p className="text-xs text-muted-foreground">
                    Tickets: {scopeText(role)} · {peopleText(role.people)}
                  </p>
                  <p className="text-xs text-muted-foreground">Rights in: {areasText(role, roles.data.modules)}</p>
                </div>
                <RowActions label={role.name} actions={[...actions, ...deleteAction]} />
              </li>
            )
          })}
        </ul>
      )}

      {roles.data && editing && (
        <RoleDialog
          editing={editing}
          modules={roles.data.modules}
          onOpenChange={(open) => !open && setEditing(null)}
        />
      )}
      {roles.data && viewing && (
        <ViewRoleDialog role={viewing} modules={roles.data.modules} onOpenChange={(open) => !open && setViewing(null)} />
      )}
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={`Delete ${deleting?.name ?? ''}?`}
        description="The role is removed for good. A role that people still have cannot be deleted."
        confirmLabel="Delete role"
        destructive
        onConfirm={() => (deleting ? deleteRole(deleting) : Promise.resolve())}
      />
    </>
  )
}

/** One box per area, with a checkbox per right. Seeing comes with any other right. */
function RightsGrid({
  modules,
  value,
  onChange,
  readOnly = false,
}: {
  modules: ModuleOut[]
  value: Rights
  onChange?: (next: Rights) => void
  readOnly?: boolean
}) {
  function toggle(module: string, action: Action, on: boolean) {
    const current = new Set(value[module] ?? [])
    if (on) {
      current.add(action)
      current.add('read')
    } else if (action === 'read') {
      current.clear() // nothing else works without seeing the area
    } else {
      current.delete(action)
    }
    const next = { ...value, [module]: ACTIONS.filter((a) => current.has(a)) }
    if (next[module].length === 0) delete next[module]
    onChange?.(next)
  }

  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {modules.map((module) => (
        <fieldset key={module.key} className="rounded-lg border p-3">
          <legend className="px-1 text-sm font-medium">{module.label}</legend>
          <div className="grid gap-1">
            {module.actions.map(({ action, hint }) => (
              <label
                key={action}
                className="flex min-h-9 cursor-pointer items-center gap-3 rounded-md px-1 text-sm has-disabled:cursor-default"
              >
                <Checkbox
                  checked={value[module.key]?.includes(action) ?? false}
                  onCheckedChange={(checked) => toggle(module.key, action, checked)}
                  disabled={readOnly}
                />
                <span>{hint}</span>
              </label>
            ))}
          </div>
        </fieldset>
      ))}
    </div>
  )
}

const roleSchema = z.object({
  name: z.string().trim().min(1, 'Enter a name for the role.').max(60, 'Use 60 characters or fewer.'),
  description: z.string().trim().max(300, 'Use 300 characters or fewer.'),
  ticket_scope: z.enum(['TEAM', 'ALL']),
  permissions: z
    .record(z.string(), z.array(z.enum(ACTIONS)))
    .refine((rights) => Object.values(rights).some((actions) => actions.length > 0), {
      message: 'Turn on at least one right.',
    }),
})
type RoleValues = z.infer<typeof roleSchema>

function startValues(editing: Editing): RoleValues {
  if (editing.mode === 'edit') {
    const { role } = editing
    return {
      name: role.name,
      description: role.description,
      ticket_scope: role.ticket_scope ?? 'TEAM',
      permissions: role.permissions,
    }
  }
  const from = editing.from
  return {
    name: from ? `Copy of ${from.name}` : '',
    description: from?.description ?? '',
    ticket_scope: from?.ticket_scope ?? 'TEAM',
    permissions: from?.permissions ?? { tickets: ['read'] },
  }
}

function RoleDialog({
  editing,
  modules,
  onOpenChange,
}: {
  editing: Editing
  modules: ModuleOut[]
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const form = useForm<RoleValues>({ resolver: zodResolver(roleSchema), defaultValues: startValues(editing) })
  const rights = useController({ control: form.control, name: 'permissions' })
  const create = useMutation(createRoleMutation())
  const update = useMutation(updateRoleMutation())
  const isEdit = editing.mode === 'edit'

  const submit = form.handleSubmit(async (values) => {
    try {
      if (editing.mode === 'edit' && editing.role.id) {
        await update.mutateAsync({ path: { role_id: editing.role.id }, body: values })
      } else {
        await create.mutateAsync({ body: values })
      }
      await invalidate(queryClient, 'listRoles', 'listRoleOptions', 'listUsers')
      toast.success(isEdit ? 'Role saved.' : `${values.name} created.`)
      onOpenChange(false)
    } catch (error) {
      showFormError(form, error, 'name')
    }
  })

  return (
    <FormDialog
      open
      wide
      onOpenChange={onOpenChange}
      title={isEdit ? `Edit ${editing.role.name}` : 'New role'}
      description="For staff accounts. Nobody can give rights they do not have themselves."
      submitLabel={isEdit ? 'Save' : 'Create role'}
      pending={create.isPending || update.isPending}
      onSubmit={() => void submit()}
    >
      <FormField control={form.control} name="name" label="Name" autoComplete="off" />
      <FormField control={form.control} name="description" label="Description (optional)" autoComplete="off" />
      <SelectField
        control={form.control}
        name="ticket_scope"
        label="Which tickets they see"
        items={SCOPES}
        description="Customers and projects follow the same rule."
      />
      <div className="space-y-2">
        <p className="text-sm font-medium">Rights</p>
        <RightsGrid modules={modules} value={rights.field.value} onChange={rights.field.onChange} />
        {rights.fieldState.error && <FieldError errors={[rights.fieldState.error]} />}
      </div>
    </FormDialog>
  )
}

function ViewRoleDialog({
  role,
  modules,
  onOpenChange,
}: {
  role: RoleOut
  modules: ModuleOut[]
  onOpenChange: (open: boolean) => void
}) {
  return (
    <Dialog open onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{role.name}</DialogTitle>
          <DialogDescription>
            {role.description} Tickets: {scopeText(role).toLowerCase()}.
          </DialogDescription>
        </DialogHeader>
        <RightsGrid modules={modules} value={role.permissions} readOnly />
      </DialogContent>
    </Dialog>
  )
}
