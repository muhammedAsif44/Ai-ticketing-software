import { t, locale, translateName } from '@/lib/i18n'
import { zodResolver } from '@hookform/resolvers/zod'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { UserPlus } from 'lucide-react'
import { useCallback, useState } from 'react'
import { type Control, type FieldPath, type FieldValues, useForm, useWatch } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { FormDialog } from '@/components/form-dialog'
import { FormField, SelectField } from '@/components/form-field'
import { FilterSelect, ListToolbar, SearchInput, StatusFilter } from '@/components/list-toolbar'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { PaginationBar } from '@/components/pagination-bar'
import { RowActions } from '@/components/row-actions'
import { StatusPill } from '@/components/status-pill'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { errorMessage } from '@/lib/api/client'
import type { CurrentUser, UserListItem, UserRole } from '@/lib/api/gen'
import {
  getOrganisationOptionsOptions,
  inviteMutation,
  listRoleOptionsOptions,
  listUsersOptions,
  updateUserMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { can, initials } from '@/lib/auth'
import { showFormError } from '@/lib/forms'
import { guardPage } from '@/lib/guards'
import { type ListSearch, listQuery, listSearchSchema, PAGE_SIZE } from '@/lib/list-search'
import { idOrNull, NONE, optionItems, ORGANISATION_QUERIES } from '@/lib/organisation'
import { cn } from '@/lib/utils'
import { emailField, fullNameField } from '@/lib/validation'

const usersSearchSchema = listSearchSchema.extend({
  role: z.enum(['ADMIN', 'AGENT', 'CUSTOMER']).optional().catch(undefined),
})

export const Route = createFileRoute('/_app/settings/users')({
  validateSearch: usersSearchSchema,
  beforeLoad: guardPage('/settings/users'),
  component: UsersPage,
})

type Placement = { department_id: string; location_id: string }

const ROLE_FILTER = { all: t('Everyone'), ADMIN: t('Admins'), AGENT: t('Other staff'), CUSTOMER: t('Requesters') }
const dateFormat = new Intl.DateTimeFormat(locale, { dateStyle: 'medium' })

/** Avatar colour per account kind, so admins and requesters stand out in the list. */
const AVATAR_TONE: Record<UserRole, string> = {
  ADMIN: 'bg-primary text-primary-foreground',
  AGENT: 'bg-primary/10 text-primary',
  CUSTOMER: 'bg-muted text-muted-foreground',
}

/** The person's role name as a small label; the exact name comes from Roles & permissions. */
function RoleBadge({ user }: { user: UserListItem }) {
  return (
    <Badge
      variant={user.role === 'CUSTOMER' ? 'outline' : 'secondary'}
      className={cn(user.role === 'ADMIN' && 'bg-primary/10 text-primary')}
    >
      {translateName(user.role_label)}
    </Badge>
  )
}

function UsersPage() {
  const { user: me } = Route.useRouteContext()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const queryClient = useQueryClient()
  const query = { ...listQuery(search), role: search.role }
  const [inviting, setInviting] = useState(false)
  const [editing, setEditing] = useState<UserListItem | null>(null)
  const [deactivating, setDeactivating] = useState<UserListItem | null>(null)
  const users = useQuery({ ...listUsersOptions({ query }), placeholderData: keepPreviousData })
  const update = useMutation(updateUserMutation())

  const setSearch = useCallback(
    (next: Partial<ListSearch & { role: UserRole }>) =>
      void navigate({ search: (prev) => ({ ...prev, page: undefined, ...next }), replace: true }),
    [navigate],
  )
  const onSearch = useCallback((text: string) => setSearch({ search: text || undefined }), [setSearch])

  async function setActive(user: UserListItem, isActive: boolean) {
    try {
      await update.mutateAsync({ path: { user_id: user.id }, body: { is_active: isActive } })
      await invalidate(queryClient, 'listUsers', ...ORGANISATION_QUERIES)
      toast.success(isActive ? t('{{name}} can sign in again.', { name: user.full_name }) : t('{{name}} deactivated.', { name: user.full_name }))
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <>
      <PageHeader
        title={t('Users')}
        description={t('Everyone who can sign in.')}
        actions={
          can(me, 'users', 'create') && (
            <Button onClick={() => setInviting(true)}>
              <UserPlus aria-hidden />{t('Invite user')}</Button>
          )
        }
      />
      <ListToolbar>
        <SearchInput label={t('Search by name or email')} value={query.search} onChange={onSearch} />
        <FilterSelect
          label={t('Account type')}
          items={ROLE_FILTER}
          value={search.role ?? 'all'}
          onChange={(role) => setSearch({ role: role === 'all' ? undefined : (role as UserRole) })}
        />
        <StatusFilter
          value={query.status}
          onChange={(status) => setSearch({ status: status === 'active' ? undefined : status })}
        />
      </ListToolbar>

      {users.isPending ? (
        <ListSkeleton />
      ) : users.isError ? (
        <ErrorState message={errorMessage(users.error)} onRetry={() => void users.refetch()} />
      ) : users.data.items.length === 0 ? (
        <EmptyState title={t('No users match')} description={t('Try another search or change the filters.')} />
      ) : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t('Name')}</TableHead>
                <TableHead className="hidden sm:table-cell">{t('Role')}</TableHead>
                <TableHead className="hidden lg:table-cell">{t('Last sign-in')}</TableHead>
                <TableHead className="w-0">{t('Status')}</TableHead>
                <TableHead className="w-0">
                  <span className="sr-only">{t('Actions')}</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {users.data.items.map((u) => {
                const isMe = u.id === me.id
                return (
                  <TableRow key={u.id}>
                    <TableCell className="max-w-0 w-full">
                      <div className="flex items-center gap-3">
                        <Avatar className="size-9 shrink-0">
                          <AvatarFallback className={cn('text-xs font-semibold', AVATAR_TONE[u.role])}>
                            {initials(u.full_name)}
                          </AvatarFallback>
                        </Avatar>
                        <div className="min-w-0">
                          <p className="truncate font-medium">
                            {u.full_name}
                            {isMe && <span className="font-normal text-muted-foreground">{' '}{t('(you)')}</span>}
                          </p>
                          <p className="truncate text-xs text-muted-foreground">{u.email}</p>
                          <div className="mt-1 sm:hidden">
                            <RoleBadge user={u} />
                          </div>
                        </div>
                      </div>
                    </TableCell>
                    <TableCell className="hidden sm:table-cell">
                      <RoleBadge user={u} />
                      {(u.department_name || u.location_name) && (
                        <span className="mt-1 block text-xs text-muted-foreground">
                          {[u.department_name, u.location_name].filter(Boolean).join(' · ')}
                        </span>
                      )}
                    </TableCell>
                    <TableCell className="hidden whitespace-nowrap lg:table-cell">
                      {u.last_login_at ? dateFormat.format(new Date(u.last_login_at)) : t('Never')}
                    </TableCell>
                    <TableCell>
                      <StatusPill active={u.is_active} invited={!u.has_password} />
                    </TableCell>
                    <TableCell>
                      <RowActions
                        label={u.full_name}
                        actions={
                          !can(me, 'users', 'update')
                            ? []
                            : [
                          { label: t('Edit'), onSelect: () => setEditing(u) },
                          ...(isMe
                            ? []
                            : [
                                u.is_active
                                  ? { label: t('Deactivate'), destructive: true, onSelect: () => setDeactivating(u) }
                                  : { label: t('Reactivate'), onSelect: () => void setActive(u, true).catch(() => {}) },
                              ]),
                              ]
                        }
                      />
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </div>
      )}
      {users.data && (
        <PaginationBar
          page={query.page}
          pageSize={PAGE_SIZE}
          total={users.data.total}
          onPage={(page) => void navigate({ search: (prev) => ({ ...prev, page }) })}
        />
      )}
      <InviteDialog me={me} open={inviting} onOpenChange={setInviting} />
      {editing && (
        <EditUserDialog
          me={me}
          user={editing}
          isMe={editing.id === me.id}
          onOpenChange={(open) => !open && setEditing(null)}
        />
      )}
      <ConfirmDialog
        open={deactivating !== null}
        onOpenChange={(open) => !open && setDeactivating(null)}
        title={t('Deactivate {{name}}?', { name: deactivating?.full_name ?? '' })}
        description={t('They are signed out now and cannot sign in again until reactivated. Their tickets and history stay.')}
        confirmLabel={t('Deactivate')}
        destructive
        onConfirm={() => (deactivating ? setActive(deactivating, false) : Promise.resolve())}
      />
    </>
  )
}

/**
 * A role as one select value: "ADMIN", "AGENT" (Support engineer),
 * "CUSTOMER" (Requester) or "role:<id>" for a custom role.
 */
function accessKey(role: UserRole, staffRoleId: string | null | undefined): string {
  return role === 'AGENT' && staffRoleId ? `role:${staffRoleId}` : role
}

function fromAccessKey(key: string): { role: UserRole; staff_role_id: string | null } {
  if (key.startsWith('role:')) return { role: 'AGENT', staff_role_id: key.slice('role:'.length) }
  return { role: key as UserRole, staff_role_id: null }
}

/** Choices for the role picker. Only an admin can make someone an admin. */
function useRoleChoices(me: CurrentUser) {
  const options = useQuery(listRoleOptionsOptions())
  const items: Record<string, string> = {}
  const descriptions: Record<string, string> = {}
  const ordered = [...(options.data ?? [])].sort((a, b) => Number(a.role === 'ADMIN') - Number(b.role === 'ADMIN'))
  for (const option of ordered) {
    if (option.role === 'ADMIN' && me.role !== 'ADMIN') continue
    const key = accessKey(option.role, option.staff_role_id)
    items[key] = option.name
    descriptions[key] = option.description
  }
  return { items, descriptions, isPending: options.isPending }
}

const inviteSchema = z.object({
  email: emailField,
  full_name: fullNameField,
  access: z.string().min(1, t('Choose a role.')),
  department_id: z.string(),
  location_id: z.string(),
})
type InviteValues = z.infer<typeof inviteSchema>

function InviteDialog({
  me,
  open,
  onOpenChange,
}: {
  me: CurrentUser
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const empty: InviteValues = { email: '', full_name: '', access: 'CUSTOMER', department_id: NONE, location_id: NONE }
  const form = useForm<InviteValues>({ resolver: zodResolver(inviteSchema), defaultValues: empty })
  const invite = useMutation(inviteMutation())
  const choices = useRoleChoices(me)
  const access = useWatch({ control: form.control, name: 'access' })

  const submit = form.handleSubmit(async ({ access: key, department_id, location_id, ...values }) => {
    try {
      await invite.mutateAsync({
        body: {
          ...values,
          ...fromAccessKey(key),
          department_id: idOrNull(department_id),
          location_id: idOrNull(location_id),
        },
      })
      await invalidate(queryClient, 'listUsers', 'listRoles', ...ORGANISATION_QUERIES)
      toast.success(t('Invite sent to {{email}}.', { email: values.email }))
      form.reset(empty)
      onOpenChange(false)
    } catch (error) {
      showFormError(form, error, 'email')
    }
  })

  return (
    <FormDialog
      open={open}
      onOpenChange={(next) => {
        onOpenChange(next)
        if (!next) form.reset(empty)
      }}
      title={t('Invite user')}
      description={t('They get an email with a link to set their password.')}
      submitLabel={t('Send invite')}
      pending={invite.isPending}
      onSubmit={() => void submit()}
    >
      <FormField control={form.control} name="email" label={t('Email')} type="email" autoComplete="off" />
      <FormField control={form.control} name="full_name" label={t('Full name')} autoComplete="off" />
      <SelectField
        control={form.control}
        name="access"
        label={t('Role')}
        items={choices.items}
        disabled={choices.isPending}
        description={choices.descriptions[access]}
      />
      <PlacementFields control={form.control} />
    </FormDialog>
  )
}

/** Department and location drop-downs, the same when inviting and editing. */
function PlacementFields<T extends FieldValues & Placement>({
  control,
  current,
}: {
  control: Control<T>
  current?: UserListItem
}) {
  const organisation = useQuery(getOrganisationOptionsOptions())
  const saved = (id: string | null | undefined, name: string | null | undefined) =>
    id && name ? { id, name } : null
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <SelectField
        control={control}
        name={'department_id' as FieldPath<T>}
        label={t('Department')}
        items={optionItems(
          organisation.data?.departments,
          t('Not set'),
          saved(current?.department_id, current?.department_name),
        )}
      />
      <SelectField
        control={control}
        name={'location_id' as FieldPath<T>}
        label={t('Location')}
        items={optionItems(
          organisation.data?.locations,
          t('Not set'),
          saved(current?.location_id, current?.location_name),
        )}
      />
    </div>
  )
}

const editSchema = z.object({
  full_name: fullNameField,
  access: z.string(),
  department_id: z.string(),
  location_id: z.string(),
})
type EditValues = z.infer<typeof editSchema>

function EditUserDialog({
  me,
  user,
  isMe,
  onOpenChange,
}: {
  me: CurrentUser
  user: UserListItem
  isMe: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const startAccess = accessKey(user.role, user.staff_role_id)
  const saved: EditValues = {
    full_name: user.full_name,
    access: startAccess,
    department_id: user.department_id ?? NONE,
    location_id: user.location_id ?? NONE,
  }
  const form = useForm<EditValues>({
    resolver: zodResolver(editSchema),
    defaultValues: saved,
  })
  const update = useMutation(updateUserMutation())
  const choices = useRoleChoices(me)
  // Nobody changes their own role; only admins change admins.
  const canChangeRole = !isMe && (user.role !== 'ADMIN' || me.role === 'ADMIN')
  const access = useWatch({ control: form.control, name: 'access' })

  const submit = form.handleSubmit(async (values) => {
    const roleChanged = canChangeRole && values.access !== startAccess
    try {
      await update.mutateAsync({
        path: { user_id: user.id },
        body: {
          full_name: values.full_name,
          ...(roleChanged ? fromAccessKey(values.access) : {}),
          // Only what changed: a deactivated department may stay, but not be picked again.
          ...(values.department_id !== saved.department_id
            ? { department_id: idOrNull(values.department_id) }
            : {}),
          ...(values.location_id !== saved.location_id ? { location_id: idOrNull(values.location_id) } : {}),
        },
      })
      await invalidate(queryClient, 'listUsers', 'listRoles', ...ORGANISATION_QUERIES)
      toast.success(t('User saved.'))
      onOpenChange(false)
    } catch (error) {
      showFormError(form, error)
    }
  })

  return (
    <FormDialog
      open
      onOpenChange={onOpenChange}
      title={t('Edit user')}
      description={user.email}
      submitLabel={t('Save')}
      pending={update.isPending}
      onSubmit={() => void submit()}
    >
      <FormField control={form.control} name="full_name" label={t('Full name')} autoComplete="off" />
      {canChangeRole ? (
        <SelectField
          control={form.control}
          name="access"
          label={t('Role')}
          items={choices.items}
          disabled={choices.isPending}
          description={choices.descriptions[access]}
        />
      ) : (
        <p className="text-sm text-muted-foreground">
          {t('Role: {{role}}', { role: translateName(user.role_label) })}
          {isMe ? t(' (you cannot change your own role)') : ''}
        </p>
      )}
      <PlacementFields control={form.control} current={user} />
    </FormDialog>
  )
}
