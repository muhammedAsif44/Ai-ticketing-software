import { zodResolver } from '@hookform/resolvers/zod'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { UserPlus } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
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
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { errorMessage } from '@/lib/api/client'
import type { UserListItem, UserRole } from '@/lib/api/gen'
import {
  inviteMutation,
  listUsersOptions,
  updateUserMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { ROLE_LABEL } from '@/lib/auth'
import { showFormError } from '@/lib/forms'
import { guardPage } from '@/lib/guards'
import { type ListSearch, listQuery, listSearchSchema, PAGE_SIZE } from '@/lib/list-search'
import { emailField, fullNameField } from '@/lib/validation'

const usersSearchSchema = listSearchSchema.extend({
  role: z.enum(['ADMIN', 'AGENT', 'CUSTOMER']).optional().catch(undefined),
})

export const Route = createFileRoute('/_app/settings/users')({
  validateSearch: usersSearchSchema,
  beforeLoad: guardPage('/settings/users'),
  component: UsersPage,
})

const ROLE_FILTER = { all: 'All roles', ADMIN: 'Admin', AGENT: 'Support staff', CUSTOMER: 'Customer' }
const STAFF_ROLES = { AGENT: 'Support staff', ADMIN: 'Admin' }
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' })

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
          <Button onClick={() => setInviting(true)}>
            <UserPlus aria-hidden />
            Invite staff
          </Button>
        }
      />
      <ListToolbar>
        <SearchInput label="Search by name or email" value={query.search} onChange={onSearch} />
        <FilterSelect
          label="Role"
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
                      <p className="truncate font-medium">
                        {u.full_name}
                        {isMe && <span className="font-normal text-muted-foreground"> (you)</span>}
                      </p>
                      <p className="truncate text-xs text-muted-foreground">{u.email}</p>
                      <p className="truncate text-xs text-muted-foreground sm:hidden">
                        {ROLE_LABEL[u.role]}
                        {u.customer_name && ` · ${u.customer_name}`}
                      </p>
                    </TableCell>
                    <TableCell className="hidden sm:table-cell">
                      {ROLE_LABEL[u.role]}
                      {u.customer_name && (
                        <span className="block text-xs text-muted-foreground">{u.customer_name}</span>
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
                        actions={[
                          { label: 'Edit', onSelect: () => setEditing(u) },
                          ...(isMe
                            ? []
                            : [
                                u.is_active
                                  ? { label: 'Deactivate', destructive: true, onSelect: () => setDeactivating(u) }
                                  : { label: 'Reactivate', onSelect: () => void setActive(u, true).catch(() => {}) },
                              ]),
                        ]}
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
      <InviteDialog open={inviting} onOpenChange={setInviting} />
      {editing && (
        <EditUserDialog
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

const inviteSchema = z.object({
  email: emailField,
  full_name: fullNameField,
  role: z.enum(['AGENT', 'ADMIN']),
})
type InviteValues = z.infer<typeof inviteSchema>

function InviteDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const queryClient = useQueryClient()
  const empty: InviteValues = { email: '', full_name: '', role: 'AGENT' }
  const form = useForm<InviteValues>({ resolver: zodResolver(inviteSchema), defaultValues: empty })
  const invite = useMutation(inviteMutation())

  const submit = form.handleSubmit(async (values) => {
    try {
      await invite.mutateAsync({ body: values })
      await invalidate(queryClient, 'listUsers')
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
      <SelectField control={form.control} name="role" label="Role" items={STAFF_ROLES} />
    </FormDialog>
  )
}

const editSchema = z.object({ full_name: fullNameField, role: z.enum(['ADMIN', 'AGENT', 'CUSTOMER']) })
type EditValues = z.infer<typeof editSchema>

function EditUserDialog({
  user,
  isMe,
  onOpenChange,
}: {
  user: UserListItem
  isMe: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const form = useForm<EditValues>({
    resolver: zodResolver(editSchema),
    defaultValues: { full_name: user.full_name, role: user.role },
  })
  const update = useMutation(updateUserMutation())
  const canChangeRole = !isMe && user.role !== 'CUSTOMER'

  useEffect(() => form.reset({ full_name: user.full_name, role: user.role }), [user, form])

  const submit = form.handleSubmit(async (values) => {
    try {
      await update.mutateAsync({
        path: { user_id: user.id },
        body: canChangeRole ? values : { full_name: values.full_name },
      })
      await invalidate(queryClient, 'listUsers', 'listContacts', 'getProject')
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
        <SelectField control={form.control} name="role" label="Role" items={STAFF_ROLES} />
      ) : (
        <p className="text-sm text-muted-foreground">
          Role: {ROLE_LABEL[user.role]}
          {isMe ? ' (you cannot change your own role)' : ''}
        </p>
      )}
    </FormDialog>
  )
}
