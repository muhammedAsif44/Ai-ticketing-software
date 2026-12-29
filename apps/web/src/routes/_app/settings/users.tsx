import { zodResolver } from '@hookform/resolvers/zod'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { UserPlus } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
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

const ROLE_FILTER = { all: 'Everyone', ADMIN: 'Admins', AGENT: 'Other staff', CUSTOMER: 'Customers' }
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

/** Avatar colour per account kind, so admins and customers stand out in the list. */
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
      {user.role_label}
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
      await invalidate(queryClient, 'listUsers', 'listContacts', 'getProject')
      toast.success(isActive ? `${user.full_name} can sign in again.` : `${user.full_name} deactivated.`)
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <>
      <PageHeader
        title="Users"
        description="Everyone who can sign in. Customer contacts are added from their company's page."
        actions={
          can(me, 'users', 'create') && (
            <Button onClick={() => setInviting(true)}>
              <UserPlus aria-hidden />
              Invite staff
            </Button>
          )
        }
      />
      <ListToolbar>
        <SearchInput label="Search by name or email" value={query.search} onChange={onSearch} />
        <FilterSelect
          label="Account type"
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
        <EmptyState title="No users match" description="Try another search or change the filters." />
      ) : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead className="hidden sm:table-cell">Role</TableHead>
                <TableHead className="hidden lg:table-cell">Last sign-in</TableHead>
                <TableHead className="w-0">Status</TableHead>
                <TableHead className="w-0">
                  <span className="sr-only">Actions</span>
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
                            {isMe && <span className="font-normal text-muted-foreground"> (you)</span>}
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
                      {u.customer_name && (
                        <span className="mt-1 block text-xs text-muted-foreground">{u.customer_name}</span>
                      )}
                    </TableCell>
                    <TableCell className="hidden whitespace-nowrap lg:table-cell">
                      {u.last_login_at ? dateFormat.format(new Date(u.last_login_at)) : 'Never'}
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
                          { label: 'Edit', onSelect: () => setEditing(u) },
                          ...(isMe
                            ? []
                            : [
                                u.is_active
                                  ? { label: 'Deactivate', destructive: true, onSelect: () => setDeactivating(u) }
                                  : { label: 'Reactivate', onSelect: () => void setActive(u, true).catch(() => {}) },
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
        title={`Deactivate ${deactivating?.full_name ?? ''}?`}
        description="They are signed out now and cannot sign in again until reactivated. Their tickets and history stay."
        confirmLabel="Deactivate"
        destructive
        onConfirm={() => (deactivating ? setActive(deactivating, false) : Promise.resolve())}
      />
    </>
  )
}

/**
 * A staff role as one select value: "ADMIN", "AGENT" (Support staff) or
 * "role:<id>" for a custom role.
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
  access: z.string().min(1, 'Choose a role.'),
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
  const empty: InviteValues = { email: '', full_name: '', access: 'AGENT' }
  const form = useForm<InviteValues>({ resolver: zodResolver(inviteSchema), defaultValues: empty })
  const invite = useMutation(inviteMutation())
  const choices = useRoleChoices(me)
  const access = useWatch({ control: form.control, name: 'access' })

  const submit = form.handleSubmit(async ({ access: key, ...values }) => {
    try {
      await invite.mutateAsync({ body: { ...values, ...fromAccessKey(key) } })
      await invalidate(queryClient, 'listUsers', 'listRoles')
      toast.success(`Invite sent to ${values.email}.`)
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
      title="Invite staff"
      description="They get an email with a link to set their password."
      submitLabel="Send invite"
      pending={invite.isPending}
      onSubmit={() => void submit()}
    >
      <FormField control={form.control} name="email" label="Email" type="email" autoComplete="off" />
      <FormField control={form.control} name="full_name" label="Full name" autoComplete="off" />
      <SelectField
        control={form.control}
        name="access"
        label="Role"
        items={choices.items}
        disabled={choices.isPending}
        description={choices.descriptions[access]}
      />
    </FormDialog>
  )
}

const editSchema = z.object({ full_name: fullNameField, access: z.string() })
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
  const form = useForm<EditValues>({
    resolver: zodResolver(editSchema),
    defaultValues: { full_name: user.full_name, access: startAccess },
  })
  const update = useMutation(updateUserMutation())
  const choices = useRoleChoices(me)
  // Customers keep their role; nobody changes their own; only admins change admins.
  const canChangeRole = !isMe && user.role !== 'CUSTOMER' && (user.role !== 'ADMIN' || me.role === 'ADMIN')
  const access = useWatch({ control: form.control, name: 'access' })

  useEffect(
    () => form.reset({ full_name: user.full_name, access: accessKey(user.role, user.staff_role_id) }),
    [user, form],
  )

  const submit = form.handleSubmit(async (values) => {
    const roleChanged = canChangeRole && values.access !== startAccess
    try {
      await update.mutateAsync({
        path: { user_id: user.id },
        body: roleChanged
          ? { full_name: values.full_name, ...fromAccessKey(values.access) }
          : { full_name: values.full_name },
      })
      await invalidate(queryClient, 'listUsers', 'listContacts', 'getProject', 'listRoles')
      toast.success('User saved.')
      onOpenChange(false)
    } catch (error) {
      showFormError(form, error)
    }
  })

  return (
    <FormDialog
      open
      onOpenChange={onOpenChange}
      title="Edit user"
      description={user.email}
      submitLabel="Save"
      pending={update.isPending}
      onSubmit={() => void submit()}
    >
      <FormField control={form.control} name="full_name" label="Full name" autoComplete="off" />
      {canChangeRole ? (
        <SelectField
          control={form.control}
          name="access"
          label="Role"
          items={choices.items}
          disabled={choices.isPending}
          description={choices.descriptions[access]}
        />
      ) : (
        <p className="text-sm text-muted-foreground">
          Role: {user.role_label}
          {isMe ? ' (you cannot change your own role)' : ''}
        </p>
      )}
    </FormDialog>
  )
}
