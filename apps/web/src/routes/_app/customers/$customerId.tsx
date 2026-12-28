import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, Link } from '@tanstack/react-router'
import { ArrowLeft, Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { FormDialog } from '@/components/form-dialog'
import { FormField } from '@/components/form-field'
import { EmptyState, ErrorState, ListSkeleton } from '@/components/page'
import { PaginationBar } from '@/components/pagination-bar'
import { NewProjectDialog } from '@/components/project-dialogs'
import { RowActions } from '@/components/row-actions'
import { StatusPill } from '@/components/status-pill'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { errorMessage } from '@/lib/api/client'
import type { ContactOut, CustomerOut } from '@/lib/api/gen'
import {
  createContactMutation,
  getCustomerOptions,
  listContactsOptions,
  listProjectsOptions,
  updateContactMutation,
  updateCustomerMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { showFormError } from '@/lib/forms'
import { guardPage } from '@/lib/guards'
import { PAGE_SIZE } from '@/lib/list-search'
import { emailField, fullNameField, nameField, optionalText, orNull } from '@/lib/validation'
import { can } from '@/lib/auth'

export const Route = createFileRoute('/_app/customers/$customerId')({
  beforeLoad: guardPage('/customers'),
  component: CustomerPage,
})

function CustomerPage() {
  const { customerId } = Route.useParams()
  const customer = useQuery(getCustomerOptions({ path: { customer_id: customerId } }))

  return (
    <>
      <Link
        to="/customers"
        className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />
        Customers
      </Link>
      {customer.isPending ? (
        <Skeleton className="h-9 w-64" />
      ) : customer.isError ? (
        <ErrorState message={errorMessage(customer.error)} onRetry={() => void customer.refetch()} />
      ) : (
        <>
          <CustomerHeader customer={customer.data} />
          <ContactsSection customer={customer.data} />
          <ProjectsSection customer={customer.data} />
        </>
      )}
    </>
  )
}

function CustomerHeader({ customer }: { customer: CustomerOut }) {
  const { user } = Route.useRouteContext()
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const update = useMutation(updateCustomerMutation())

  async function setActive(isActive: boolean) {
    try {
      await update.mutateAsync({ path: { customer_id: customer.id }, body: { is_active: isActive } })
      await invalidate(queryClient, 'getCustomer', 'listCustomers', 'listContacts')
      toast.success(isActive ? `${customer.name} reactivated.` : `${customer.name} deactivated.`)
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-2xl font-semibold tracking-tight break-words">{customer.name}</h1>
          <StatusPill active={customer.is_active} />
        </div>
        <p className="text-sm text-muted-foreground">Customer company</p>
      </div>
      {can(user, 'customers', 'update') && (
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setEditing(true)}>
            Edit
          </Button>
          {customer.is_active ? (
            <Button variant="outline" onClick={() => setConfirming(true)}>
              Deactivate
            </Button>
          ) : (
            <Button variant="outline" disabled={update.isPending} onClick={() => void setActive(true).catch(() => {})}>
              Reactivate
            </Button>
          )}
        </div>
      )}
      <EditCustomerDialog customer={customer} open={editing} onOpenChange={setEditing} />
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={`Deactivate ${customer.name}?`}
        description="Its contacts are signed out and can no longer sign in. Projects, tickets and history stay. You can reactivate it later."
        confirmLabel="Deactivate"
        destructive
        onConfirm={() => setActive(false)}
      />
    </div>
  )
}

const customerSchema = z.object({ name: nameField })

function EditCustomerDialog({
  customer,
  open,
  onOpenChange,
}: {
  customer: CustomerOut
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const form = useForm<z.infer<typeof customerSchema>>({
    resolver: zodResolver(customerSchema),
    defaultValues: { name: customer.name },
  })
  const update = useMutation(updateCustomerMutation())

  useEffect(() => {
    if (open) form.reset({ name: customer.name })
  }, [open, customer, form])

  const submit = form.handleSubmit(async (values) => {
    try {
      await update.mutateAsync({ path: { customer_id: customer.id }, body: values })
      await invalidate(queryClient, 'getCustomer', 'listCustomers', 'listProjects')
      toast.success('Customer saved.')
      onOpenChange(false)
    } catch (error) {
      showFormError(form, error, 'name')
    }
  })

  return (
    <FormDialog
      open={open}
      onOpenChange={onOpenChange}
      title="Edit customer"
      submitLabel="Save"
      pending={update.isPending}
      onSubmit={() => void submit()}
    >
      <FormField control={form.control} name="name" label="Company name" />
    </FormDialog>
  )
}

// --- Contacts ---

function ContactsSection({ customer }: { customer: CustomerOut }) {
  const { user } = Route.useRouteContext()
  const queryClient = useQueryClient()
  const [page, setPage] = useState(1)
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<ContactOut | null>(null)
  const [deactivating, setDeactivating] = useState<ContactOut | null>(null)
  const contacts = useQuery(
    listContactsOptions({
      path: { customer_id: customer.id },
      query: { status: 'all', page, page_size: PAGE_SIZE },
    }),
  )
  const update = useMutation(updateContactMutation())
  const canAdd = can(user, 'customers', 'create')
  const canEdit = can(user, 'customers', 'update')

  async function setActive(contact: ContactOut, isActive: boolean) {
    try {
      await update.mutateAsync({ path: { contact_id: contact.id }, body: { is_active: isActive } })
      await invalidate(queryClient, 'listContacts', 'listUsers')
      toast.success(isActive ? `${contact.full_name} can sign in again.` : `${contact.full_name} deactivated.`)
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <section aria-labelledby="contacts-heading" className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h2 id="contacts-heading" className="text-lg font-semibold">
          Contacts
        </h2>
        {canAdd && customer.is_active && (
          <Button variant="outline" onClick={() => setAdding(true)}>
            <Plus aria-hidden />
            Add contact
          </Button>
        )}
      </div>
      {contacts.isPending ? (
        <ListSkeleton rows={2} />
      ) : contacts.isError ? (
        <ErrorState message={errorMessage(contacts.error)} onRetry={() => void contacts.refetch()} />
      ) : contacts.data.items.length === 0 ? (
        <EmptyState
          title="No contacts yet"
          description={
            canAdd
              ? 'Add the people at this company who raise tickets. Each gets an email to set a password.'
              : undefined
          }
        />
      ) : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead className="hidden md:table-cell">Phone</TableHead>
                <TableHead className="hidden md:table-cell">Job title</TableHead>
                <TableHead className="w-0">Status</TableHead>
                {canEdit && <TableHead className="w-0"><span className="sr-only">Actions</span></TableHead>}
              </TableRow>
            </TableHeader>
            <TableBody>
              {contacts.data.items.map((c) => (
                <TableRow key={c.id}>
                  <TableCell className="max-w-0 w-full">
                    <p className="truncate font-medium">{c.full_name}</p>
                    <p className="truncate text-xs text-muted-foreground">{c.email}</p>
                  </TableCell>
                  <TableCell className="hidden md:table-cell">{c.phone ?? '-'}</TableCell>
                  <TableCell className="hidden md:table-cell">{c.job_title ?? '-'}</TableCell>
                  <TableCell>
                    <StatusPill active={c.is_active} invited={!c.has_password} />
                  </TableCell>
                  {canEdit && (
                    <TableCell>
                      <RowActions
                        label={c.full_name}
                        actions={[
                          { label: 'Edit', onSelect: () => setEditing(c) },
                          c.is_active
                            ? { label: 'Deactivate', destructive: true, onSelect: () => setDeactivating(c) }
                            : { label: 'Reactivate', onSelect: () => void setActive(c, true).catch(() => {}) },
                        ]}
                      />
                    </TableCell>
                  )}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {contacts.data && (
        <PaginationBar page={page} pageSize={PAGE_SIZE} total={contacts.data.total} onPage={setPage} />
      )}
      <ContactDialog customerId={customer.id} open={adding} onOpenChange={setAdding} />
      {editing && (
        <ContactDialog
          customerId={customer.id}
          contact={editing}
          open
          onOpenChange={(open) => !open && setEditing(null)}
        />
      )}
      <ConfirmDialog
        open={deactivating !== null}
        onOpenChange={(open) => !open && setDeactivating(null)}
        title={`Deactivate ${deactivating?.full_name ?? ''}?`}
        description="They are signed out and can no longer sign in. Their tickets and messages stay."
        confirmLabel="Deactivate"
        destructive
        onConfirm={() => (deactivating ? setActive(deactivating, false) : Promise.resolve())}
      />
    </section>
  )
}

const contactSchema = z.object({
  email: emailField,
  full_name: fullNameField,
  phone: optionalText(50, 'Phone'),
  job_title: optionalText(100, 'Job title'),
})
type ContactValues = z.infer<typeof contactSchema>

/** Add a contact (no `contact`) or edit one. Email cannot change after adding. */
function ContactDialog({
  customerId,
  contact,
  open,
  onOpenChange,
}: {
  customerId: string
  contact?: ContactOut
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const empty: ContactValues = { email: '', full_name: '', phone: '', job_title: '' }
  const form = useForm<ContactValues>({
    resolver: zodResolver(contactSchema),
    defaultValues: contact
      ? {
          email: contact.email,
          full_name: contact.full_name,
          phone: contact.phone ?? '',
          job_title: contact.job_title ?? '',
        }
      : empty,
  })
  const create = useMutation(createContactMutation())
  const update = useMutation(updateContactMutation())

  const submit = form.handleSubmit(async (values) => {
    const details = {
      full_name: values.full_name,
      phone: orNull(values.phone),
      job_title: orNull(values.job_title),
    }
    try {
      if (contact) {
        await update.mutateAsync({ path: { contact_id: contact.id }, body: details })
        toast.success('Contact saved.')
      } else {
        await create.mutateAsync({
          path: { customer_id: customerId },
          body: { ...details, email: values.email },
        })
        toast.success(`Invite sent to ${values.email}.`)
        form.reset(empty)
      }
      await invalidate(queryClient, 'listContacts', 'getCustomer', 'listCustomers', 'listUsers')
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
        if (!next && !contact) form.reset(empty)
      }}
      title={contact ? 'Edit contact' : 'Add contact'}
      description={
        contact ? undefined : 'They get an email with a link to set their password and sign in.'
      }
      submitLabel={contact ? 'Save' : 'Add and send invite'}
      pending={create.isPending || update.isPending}
      onSubmit={() => void submit()}
    >
      <FormField
        control={form.control}
        name="email"
        label="Email"
        type="email"
        autoComplete="off"
        disabled={contact !== undefined}
        description={contact ? 'Email cannot be changed.' : undefined}
      />
      <FormField control={form.control} name="full_name" label="Full name" autoComplete="off" />
      <FormField control={form.control} name="phone" label="Phone (optional)" type="tel" autoComplete="off" />
      <FormField control={form.control} name="job_title" label="Job title (optional)" autoComplete="off" />
    </FormDialog>
  )
}

// --- Projects ---

function ProjectsSection({ customer }: { customer: CustomerOut }) {
  const { user } = Route.useRouteContext()
  const [creating, setCreating] = useState(false)
  const projects = useQuery(
    listProjectsOptions({ query: { customer_id: customer.id, status: 'all', page_size: 100 } }),
  )

  return (
    <section aria-labelledby="projects-heading" className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h2 id="projects-heading" className="text-lg font-semibold">
          Projects
        </h2>
        {can(user, 'projects', 'create') && customer.is_active && (
          <Button variant="outline" onClick={() => setCreating(true)}>
            <Plus aria-hidden />
            New project
          </Button>
        )}
      </div>
      {projects.isPending ? (
        <ListSkeleton rows={2} />
      ) : projects.isError ? (
        <ErrorState message={errorMessage(projects.error)} onRetry={() => void projects.refetch()} />
      ) : projects.data.items.length === 0 ? (
        <EmptyState title="No projects yet" />
      ) : (
        <ul className="divide-y overflow-hidden rounded-xl border bg-card" aria-label="Projects">
          {projects.data.items.map((p) => (
            <li key={p.id} className="flex items-center gap-3 p-3">
              <div className="min-w-0 flex-1">
                <Link
                  to="/projects/$projectId"
                  params={{ projectId: p.id }}
                  className="block truncate font-medium hover:underline"
                >
                  {p.name}
                </Link>
                <p className="text-xs text-muted-foreground">
                  Team: {p.member_count} {p.member_count === 1 ? 'person' : 'people'}
                </p>
              </div>
              <StatusPill active={p.is_active} />
            </li>
          ))}
        </ul>
      )}
      <NewProjectDialog open={creating} onOpenChange={setCreating} customerId={customer.id} />
    </section>
  )
}
