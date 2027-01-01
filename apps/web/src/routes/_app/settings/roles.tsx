import { t, translateName } from '@/lib/i18n'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { Check, ChevronRight, Copy, Lock, Pencil, Plus, ShieldCheck, Trash2, Users } from 'lucide-react'
import { type ReactNode, useRef, useState } from 'react'
import { useController, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { FormField, SelectField } from '@/components/form-field'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { FieldError } from '@/components/ui/field'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api/client'
import type { CurrentUser, ModuleOut, RoleOut, TicketScope } from '@/lib/api/gen'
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
import { cn } from '@/lib/utils'

const searchSchema = z.object({
  // The selected role: its id, or admin / support / customer for built-in ones.
  role: z.string().optional().catch(undefined),
})

export const Route = createFileRoute('/_app/settings/roles')({
  validateSearch: searchSchema,
  beforeLoad: guardPage('/settings/roles'),
  component: RolesPage,
})

const ACTIONS = ['read', 'create', 'update', 'delete'] as const
/** Column names, as in attendance and access-control software. */
const ACTION_LABEL: Record<Action, string> = { read: t('View'), create: t('Add'), update: t('Edit'), delete: t('Delete') }
const SCOPES: Record<TicketScope, string> = {
  TEAM: t("Their teams' tickets"),
  ALL: t('All tickets'),
}
type Rights = Record<string, Action[]>

const roleKey = (role: RoleOut) => role.id ?? role.kind

function scopeText(role: RoleOut): string {
  return role.ticket_scope ? SCOPES[role.ticket_scope] : t('Their own tickets')
}

function peopleText(count: number): string {
  if (count === 0) return t('Nobody yet')
  return t('{{count}} people', { count })
}

/** Mode of the right-hand panel. */
type Mode = { kind: 'view' } | { kind: 'create'; from?: RoleOut } | { kind: 'edit'; role: RoleOut }

function RolesPage() {
  const { user: me } = Route.useRouteContext()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const queryClient = useQueryClient()
  const roles = useQuery(listRolesOptions())
  const remove = useMutation(deleteRoleMutation())
  const [mode, setMode] = useState<Mode>({ kind: 'view' })
  const [deleting, setDeleting] = useState<RoleOut | null>(null)
  const panel = useRef<HTMLDivElement>(null)
  const canCreate = can(me, 'roles', 'create')

  const list = roles.data?.roles ?? []
  const selected = list.find((r) => roleKey(r) === search.role) ?? list[0]

  /** Show a role (or the form) and, on phones, scroll down to it. */
  function open(next: Mode, key?: string) {
    setMode(next)
    if (key !== undefined) void navigate({ search: { role: key }, replace: true })
    if (window.matchMedia('(max-width: 1023px)').matches) {
      requestAnimationFrame(() => panel.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
    }
  }

  async function deleteRole(role: RoleOut) {
    if (!role.id) return
    try {
      await remove.mutateAsync({ path: { role_id: role.id } })
      await invalidate(queryClient, 'listRoles', 'listRoleOptions')
      toast.success(t('{{name}} deleted.', { name: role.name }))
      void navigate({ search: {}, replace: true })
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <>
      <PageHeader
        title={t('Roles & permissions')}
        description={t('Pick a role to see what it may do. Built-in roles are fixed; copy one to make your own staff role.')}
        actions={
          canCreate && (
            <Button onClick={() => open({ kind: 'create' })}>
              <Plus aria-hidden />{t('New role')}</Button>
          )
        }
      />
      {roles.isPending ? (
        <div className="grid items-start gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
          <ListSkeleton rows={4} />
          <Skeleton className="h-96 w-full rounded-xl" />
        </div>
      ) : roles.isError ? (
        <ErrorState message={errorMessage(roles.error)} onRetry={() => void roles.refetch()} />
      ) : list.length === 0 || !selected ? (
        <EmptyState title={t('No roles')} />
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
          <RoleList
            roles={list}
            selectedKey={mode.kind === 'create' ? null : roleKey(selected)}
            me={me}
            onSelect={(role) => open({ kind: 'view' }, roleKey(role))}
          />
          <div ref={panel} className="min-w-0 scroll-mt-20">
            {mode.kind === 'view' ? (
              <RoleDetail
                key={roleKey(selected)}
                role={selected}
                modules={roles.data.modules}
                me={me}
                onEdit={() => open({ kind: 'edit', role: selected })}
                onCopy={() => open({ kind: 'create', from: selected })}
                onDelete={() => setDeleting(selected)}
              />
            ) : (
              <RoleEditor
                key={mode.kind === 'edit' ? `edit-${roleKey(mode.role)}` : `new-${mode.from ? roleKey(mode.from) : ''}`}
                mode={mode}
                modules={roles.data.modules}
                onCancel={() => setMode({ kind: 'view' })}
                onSaved={(role) => open({ kind: 'view' }, roleKey(role))}
              />
            )}
          </div>
        </div>
      )}
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(isOpen) => !isOpen && setDeleting(null)}
        title={t('Delete {{name}}?', { name: deleting?.name ?? '' })}
        description={t('The role is removed for good. A role that people still have cannot be deleted.')}
        confirmLabel={t('Delete role')}
        destructive
        onConfirm={() => (deleting ? deleteRole(deleting) : Promise.resolve())}
      />
    </>
  )
}

/** Role names are unique, so a custom role with my role's name is my own role. */
function isMine(role: RoleOut, me: CurrentUser) {
  return role.kind === 'custom' && role.name === me.role_label
}

function RoleList({
  roles,
  selectedKey,
  me,
  onSelect,
}: {
  roles: RoleOut[]
  selectedKey: string | null
  me: CurrentUser
  onSelect: (role: RoleOut) => void
}) {
  const builtIn = roles.filter((r) => r.kind !== 'custom')
  const custom = roles.filter((r) => r.kind === 'custom')
  return (
    <nav aria-label={t('Roles')} className="overflow-hidden rounded-xl border bg-card lg:sticky lg:top-20">
      {[
        [t('Built-in'), builtIn],
        [t('Your staff roles'), custom],
      ].map(([title, items]) =>
        (items as RoleOut[]).length === 0 ? null : (
          <div key={title as string} className="border-b last:border-b-0">
            <p className="px-4 pt-3 pb-1 text-xs font-medium text-muted-foreground">{title as string}</p>
            <ul className="p-1.5 pt-0">
              {(items as RoleOut[]).map((role) => {
                const active = roleKey(role) === selectedKey
                return (
                  <li key={roleKey(role)}>
                    <button
                      type="button"
                      onClick={() => onSelect(role)}
                      aria-current={active ? 'true' : undefined}
                      className={cn(
                        'flex min-h-11 w-full items-center gap-3 rounded-lg px-2.5 py-2 text-start text-sm outline-none transition-colors focus-visible:ring-2 focus-visible:ring-ring',
                        active ? 'bg-primary/10 text-foreground' : 'hover:bg-muted',
                      )}
                    >
                      <span
                        className={cn(
                          'flex size-8 shrink-0 items-center justify-center rounded-lg',
                          active ? 'bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground',
                        )}
                      >
                        {role.kind === 'custom' ? <ShieldCheck className="size-4" aria-hidden /> : <Lock className="size-4" aria-hidden />}
                      </span>
                      <span className="grid min-w-0 flex-1">
                        <span className="truncate font-medium">
                          {translateName(role.name)}
                          {isMine(role, me) && <span className="font-normal text-muted-foreground">{' '}{t('(yours)')}</span>}
                        </span>
                        <span className="truncate text-xs text-muted-foreground">{peopleText(role.people)}</span>
                      </span>
                      <ChevronRight
                        className={cn('size-4 shrink-0', active ? 'text-primary' : 'text-muted-foreground/60')}
                        aria-hidden
                      />
                    </button>
                  </li>
                )
              })}
            </ul>
          </div>
        ),
      )}
    </nav>
  )
}

function RoleDetail({
  role,
  modules,
  me,
  onEdit,
  onCopy,
  onDelete,
}: {
  role: RoleOut
  modules: ModuleOut[]
  me: CurrentUser
  onEdit: () => void
  onCopy: () => void
  onDelete: () => void
}) {
  const builtIn = role.kind !== 'custom'
  const mine = isMine(role, me)
  const canEdit = !builtIn && !mine && can(me, 'roles', 'update')
  const canDelete = !builtIn && !mine && can(me, 'roles', 'delete')
  const note = builtIn
    ? t('Built-in roles cannot change. Make a copy to start a new staff role from it.')
    : mine
      ? t('This is your own role. Another admin has to change it.')
      : null

  return (
    <section aria-labelledby="role-title" className="overflow-hidden rounded-xl border bg-card">
      <header className="flex flex-col gap-4 border-b p-4 sm:flex-row sm:items-start sm:p-6">
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h2 id="role-title" className="text-lg font-semibold tracking-tight">
              {translateName(role.name)}
            </h2>
            {builtIn ? (
              <Badge variant="secondary">
                <Lock aria-hidden />{t('Built-in')}</Badge>
            ) : (
              <Badge variant="outline">{t('Custom')}</Badge>
            )}
          </div>
          {role.description && <p className="max-w-[65ch] text-sm text-muted-foreground">{translateName(role.description)}</p>}
        </div>
        <div className="flex flex-wrap gap-2">
          {can(me, 'roles', 'create') && role.kind !== 'customer' && (
            <Button variant="outline" onClick={onCopy}>
              <Copy aria-hidden />{t('Make a copy')}</Button>
          )}
          {canEdit && (
            <Button onClick={onEdit}>
              <Pencil aria-hidden />{t('Edit')}</Button>
          )}
          {canDelete && (
            <Button variant="ghost" className="text-destructive hover:text-destructive" onClick={onDelete}>
              <Trash2 aria-hidden />{t('Delete')}</Button>
          )}
        </div>
      </header>
      <dl className="grid grid-cols-2 gap-4 border-b p-4 sm:grid-cols-3 sm:p-6">
        <Fact label={t('Tickets they see')}>{scopeText(role)}</Fact>
        <Fact label={t('People with this role')}>
          <span className="inline-flex items-center gap-1.5">
            <Users className="size-4 text-muted-foreground" aria-hidden />
            {peopleText(role.people)}
          </span>
        </Fact>
        <Fact label={t('Rights turned on')}>
          {t('{{on}} of {{total}}', { on: countRights(role.permissions), total: countAll(modules) })}
        </Fact>
      </dl>
      <div className="space-y-3 p-4 sm:p-6">
        <h3 className="text-sm font-medium">{t('Permissions')}</h3>
        <PermissionMatrix modules={modules} value={role.permissions} readOnly />
        <ul aria-label={t('What the marks mean')} className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted-foreground">
          <li className="flex items-center gap-1.5">
            <span className="flex size-4 items-center justify-center rounded-full bg-primary/10 text-primary">
              <Check className="size-3" aria-hidden />
            </span>{t('Allowed')}</li>
          <li className="flex items-center gap-1.5">
            <span className="flex size-4 items-center justify-center">
              <span className="size-1.5 rounded-full bg-muted-foreground/40" aria-hidden />
            </span>{t('Not allowed')}</li>
          <li className="flex items-center gap-1.5">
            <span className="w-4 text-center" aria-hidden>
              -
            </span>{t('Not used in that area')}</li>
        </ul>
        {note && <p className="text-sm text-muted-foreground">{note}</p>}
        {role.people > 0 && can(me, 'users', 'read') && (
          <Link to="/settings/users" className="inline-block text-sm font-medium text-primary hover:underline">{t('Change who has which role on the Users page')}</Link>
        )}
      </div>
    </section>
  )
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0 space-y-1">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd className="text-sm font-medium">{children}</dd>
    </div>
  )
}

const countRights = (rights: Rights) => Object.values(rights).reduce((n, actions) => n + actions.length, 0)
const countAll = (modules: ModuleOut[]) => modules.reduce((n, m) => n + m.actions.length, 0)

/**
 * The rights table: one row per area, one column per action, like the
 * permission screens of access-control software. "All" ticks a whole row;
 * the box under a column name ticks that action everywhere. Seeing an area
 * (View) comes with any other right in it.
 */
function PermissionMatrix({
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
  const supports = (m: ModuleOut, action: Action) => m.actions.some((a) => a.action === action)
  const has = (rights: Rights, m: ModuleOut, action: Action) => rights[m.key]?.includes(action) ?? false

  function apply(rights: Rights, m: ModuleOut, action: Action, on: boolean): Rights {
    const current = new Set(rights[m.key] ?? [])
    if (on) {
      current.add(action)
      current.add('read')
    } else if (action === 'read') {
      current.clear() // nothing else works without seeing the area
    } else {
      current.delete(action)
    }
    const next = { ...rights, [m.key]: ACTIONS.filter((a) => current.has(a)) }
    if (next[m.key].length === 0) delete next[m.key]
    return next
  }

  const toggle = (m: ModuleOut, action: Action, on: boolean) => onChange?.(apply(value, m, action, on))
  const toggleRow = (m: ModuleOut, on: boolean) => {
    const next = { ...value }
    if (on) next[m.key] = m.actions.map((a) => a.action)
    else delete next[m.key]
    onChange?.(next)
  }
  const toggleColumn = (action: Action, on: boolean) =>
    onChange?.(modules.filter((m) => supports(m, action)).reduce((rights, m) => apply(rights, m, action, on), value))

  return (
    <div className="overflow-x-auto rounded-lg border">
      <table className="w-full min-w-[19rem] border-collapse text-sm">
        <caption className="sr-only">{t('Rights of this role, per area')}</caption>
        <thead className="bg-muted/60">
          <tr>
            <th scope="col" className="px-3 py-2.5 text-start font-medium sm:px-4">{t('Area')}</th>
            {ACTIONS.map((action) => {
              const able = modules.filter((m) => supports(m, action))
              const on = able.filter((m) => has(value, m, action)).length
              return (
                <th key={action} scope="col" className="w-11 px-0.5 py-2.5 text-center text-xs font-medium sm:w-20 sm:px-1 sm:text-sm">
                  <span className="flex flex-col items-center gap-2">
                    {ACTION_LABEL[action]}
                    {!readOnly && (
                      <Checkbox
                        aria-label={t('{{action}} in every area', { action: ACTION_LABEL[action] })}
                        checked={on > 0 && on === able.length}
                        indeterminate={on > 0 && on < able.length}
                        onCheckedChange={(checked) => toggleColumn(action, checked)}
                      />
                    )}
                  </span>
                </th>
              )
            })}
            {!readOnly && (
              <th scope="col" className="w-11 border-s px-0.5 py-2.5 text-center text-xs font-medium sm:w-20 sm:px-1 sm:text-sm">{t('All')}</th>
            )}
          </tr>
        </thead>
        <tbody>
          {modules.map((m) => {
            const on = m.actions.filter((a) => has(value, m, a.action)).length
            return (
              <tr key={m.key} className="border-t transition-colors hover:bg-muted/30">
                <th scope="row" className="px-3 py-3 text-start font-medium sm:px-4">
                  {translateName(m.label)}
                  <span className="block text-xs font-normal text-muted-foreground tabular-nums">
                    {on === 0 ? t('No access') : t('{{on}} of {{total}}', { on, total: m.actions.length })}
                  </span>
                </th>
                {ACTIONS.map((action) => {
                  const right = m.actions.find((a) => a.action === action)
                  const checked = has(value, m, action)
                  return (
                    <td key={action} className="px-0.5 py-3 text-center sm:px-1" title={right && translateName(right.hint)}>
                      {!right ? (
                        <span className="text-muted-foreground/50">
                          <span aria-hidden>-</span>
                          <span className="sr-only">{t('Not used in this area')}</span>
                        </span>
                      ) : readOnly ? (
                        checked ? (
                          <span className="mx-auto flex size-6 items-center justify-center rounded-full bg-primary/10 text-primary">
                            <Check className="size-3.5" aria-hidden />
                            <span className="sr-only">{t('{{hint}}: allowed', { hint: translateName(right.hint) })}</span>
                          </span>
                        ) : (
                          <span className="mx-auto flex size-6 items-center justify-center">
                            <span className="size-1.5 rounded-full bg-muted-foreground/30" aria-hidden />
                            <span className="sr-only">{t('{{hint}}: not allowed', { hint: translateName(right.hint) })}</span>
                          </span>
                        )
                      ) : (
                        <span className="flex justify-center">
                          <Checkbox
                            aria-label={translateName(right.hint)}
                            checked={checked}
                            onCheckedChange={(next) => toggle(m, action, next)}
                          />
                        </span>
                      )}
                    </td>
                  )
                })}
                {!readOnly && (
                  <td className="border-s px-0.5 py-3 text-center sm:px-1">
                    <span className="flex justify-center">
                      <Checkbox
                        aria-label={t('Every right in {{area}}', { area: translateName(m.label) })}
                        checked={on > 0 && on === m.actions.length}
                        indeterminate={on > 0 && on < m.actions.length}
                        onCheckedChange={(next) => toggleRow(m, next)}
                      />
                    </span>
                  </td>
                )}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

const roleSchema = z.object({
  name: z.string().trim().min(1, t('Enter a name for the role.')).max(60, t('Use 60 characters or fewer.')),
  description: z.string().trim().max(300, t('Use 300 characters or fewer.')),
  ticket_scope: z.enum(['TEAM', 'ALL']),
  permissions: z
    .record(z.string(), z.array(z.enum(ACTIONS)))
    .refine((rights) => Object.values(rights).some((actions) => actions.length > 0), {
      message: t('Turn on at least one right.'),
    }),
})
type RoleValues = z.infer<typeof roleSchema>

function startValues(mode: Exclude<Mode, { kind: 'view' }>): RoleValues {
  if (mode.kind === 'edit') {
    const { role } = mode
    return {
      name: role.name,
      description: role.description,
      ticket_scope: role.ticket_scope ?? 'TEAM',
      permissions: role.permissions,
    }
  }
  const from = mode.from
  return {
    name: from ? t('Copy of {{name}}', { name: from.name }) : '',
    description: from?.description ?? '',
    ticket_scope: from?.ticket_scope ?? 'TEAM',
    permissions: from?.permissions ?? { tickets: ['read'] },
  }
}

/** New role, copy or edit, in the right-hand panel. */
function RoleEditor({
  mode,
  modules,
  onCancel,
  onSaved,
}: {
  mode: Exclude<Mode, { kind: 'view' }>
  modules: ModuleOut[]
  onCancel: () => void
  onSaved: (role: RoleOut) => void
}) {
  const queryClient = useQueryClient()
  const form = useForm<RoleValues>({ resolver: zodResolver(roleSchema), defaultValues: startValues(mode) })
  const rights = useController({ control: form.control, name: 'permissions' })
  const create = useMutation(createRoleMutation())
  const update = useMutation(updateRoleMutation())
  const isEdit = mode.kind === 'edit'
  const pending = create.isPending || update.isPending

  const submit = form.handleSubmit(async (values) => {
    try {
      const saved =
        mode.kind === 'edit' && mode.role.id
          ? await update.mutateAsync({ path: { role_id: mode.role.id }, body: values })
          : await create.mutateAsync({ body: values })
      await invalidate(queryClient, 'listRoles', 'listRoleOptions', 'listUsers')
      toast.success(isEdit ? t('Role saved.') : t('{{name}} created.', { name: values.name }))
      onSaved(saved)
    } catch (error) {
      showFormError(form, error, 'name')
    }
  })

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void submit()
      }}
      aria-labelledby="role-form-title"
      className="overflow-hidden rounded-xl border bg-card"
    >
      <header className="border-b p-4 sm:p-6">
        <h2 id="role-form-title" className="text-lg font-semibold tracking-tight">
          {isEdit ? t('Edit {{name}}', { name: mode.role.name }) : mode.from ? t('Copy of {{name}}', { name: mode.from.name }) : t('New role')}
        </h2>
        <p className="text-sm text-muted-foreground">{t('For staff accounts. Nobody can give rights they do not have themselves.')}</p>
      </header>
      <div className="grid gap-4 border-b p-4 sm:grid-cols-2 sm:p-6">
        <FormField control={form.control} name="name" label={t('Role name')} autoComplete="off" />
        <SelectField
          control={form.control}
          name="ticket_scope"
          label={t('Tickets they see')}
          items={SCOPES}
          description={t('Tickets they own or help on are always included.')}
        />
        <div className="sm:col-span-2">
          <FormField control={form.control} name="description" label={t('Description (optional)')} autoComplete="off" />
        </div>
      </div>
      <div className="space-y-3 p-4 sm:p-6">
        <h3 className="text-sm font-medium">{t('Permissions')}</h3>
        <PermissionMatrix modules={modules} value={rights.field.value} onChange={rights.field.onChange} />
        {rights.fieldState.error && <FieldError errors={[rights.fieldState.error]} />}
      </div>
      <footer className="flex flex-col-reverse gap-2 border-t bg-muted/30 p-4 sm:flex-row sm:justify-end sm:px-6">
        <Button type="button" variant="outline" onClick={onCancel} disabled={pending}>{t('Cancel')}</Button>
        <Button type="submit" disabled={pending}>
          {pending ? t('Saving...') : isEdit ? t('Save changes') : t('Create role')}
        </Button>
      </footer>
    </form>
  )
}
