import { zodResolver } from '@hookform/resolvers/zod'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { Plus } from 'lucide-react'
import { useCallback, useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { FormDialog } from '@/components/form-dialog'
import { FormField } from '@/components/form-field'
import { ListToolbar, SearchInput, StatusFilter } from '@/components/list-toolbar'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { PaginationBar } from '@/components/pagination-bar'
import { StatusPill } from '@/components/status-pill'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { errorMessage } from '@/lib/api/client'
import {
  createCustomerMutation,
  listCustomersOptions,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { showFormError } from '@/lib/forms'
import { guardPage } from '@/lib/guards'
import { type ListSearch, listQuery, listSearchSchema, PAGE_SIZE } from '@/lib/list-search'
import { nameField } from '@/lib/validation'
import { can } from '@/lib/auth'

export const Route = createFileRoute('/_app/customers/')({
  validateSearch: listSearchSchema,
  beforeLoad: guardPage('/customers'),
  component: CustomersPage,
})

function plural(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? '' : 's'}`
}

function CustomersPage() {
  const { user } = Route.useRouteContext()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const query = listQuery(search)
  const [creating, setCreating] = useState(false)
  const customers = useQuery({
    ...listCustomersOptions({ query }),
    placeholderData: keepPreviousData,
  })

  const setSearch = useCallback(
    (next: Partial<ListSearch>) =>
      void navigate({ search: (prev) => ({ ...prev, page: undefined, ...next }), replace: true }),
    [navigate],
  )
  const onSearch = useCallback((text: string) => setSearch({ search: text || undefined }), [setSearch])

  return (
    <>
      <PageHeader
        title="Customers"
        description="Client companies, their contacts and projects."
        actions={
          can(user, 'customers', 'create') && (
            <Button onClick={() => setCreating(true)}>
              <Plus aria-hidden />
              New customer
            </Button>
          )
        }
      />
      <ListToolbar>
        <SearchInput label="Search customers" value={query.search} onChange={onSearch} />
        <StatusFilter
          value={query.status}
          onChange={(status) => setSearch({ status: status === 'active' ? undefined : status })}
        />
      </ListToolbar>

      {customers.isPending ? (
        <ListSkeleton />
      ) : customers.isError ? (
        <ErrorState message={errorMessage(customers.error)} onRetry={() => void customers.refetch()} />
      ) : customers.data.items.length === 0 ? (
        <EmptyState
          title={query.search ? `No customers match "${query.search}"` : 'No customers yet'}
          description={
            query.search
              ? 'Try another name, or change the status filter.'
              : can(user, 'customers', 'create')
                ? 'Add the first client company with New customer.'
                : 'You are not on any project team yet.'
          }
        />
      ) : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead className="hidden text-right sm:table-cell">Contacts</TableHead>
                <TableHead className="hidden text-right sm:table-cell">Projects</TableHead>
                <TableHead className="w-0">Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {customers.data.items.map((c) => (
                <TableRow key={c.id}>
                  <TableCell className="max-w-0 w-full">
                    <Link
                      to="/customers/$customerId"
                      params={{ customerId: c.id }}
                      className="block truncate font-medium hover:underline"
                    >
                      {c.name}
                    </Link>
                    <span className="text-xs text-muted-foreground sm:hidden">
                      {plural(c.contact_count, 'contact')}, {plural(c.project_count, 'project')}
                    </span>
                  </TableCell>
                  <TableCell className="hidden text-right tabular-nums sm:table-cell">
                    {c.contact_count}
                  </TableCell>
                  <TableCell className="hidden text-right tabular-nums sm:table-cell">
                    {c.project_count}
                  </TableCell>
                  <TableCell>
                    <StatusPill active={c.is_active} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {customers.data && (
        <PaginationBar
          page={query.page}
          pageSize={PAGE_SIZE}
          total={customers.data.total}
          onPage={(page) => void navigate({ search: (prev) => ({ ...prev, page }) })}
        />
      )}
      <NewCustomerDialog open={creating} onOpenChange={setCreating} />
    </>
  )
}

const customerSchema = z.object({ name: nameField })
type CustomerValues = z.infer<typeof customerSchema>

function NewCustomerDialog({
  open,
  onOpenChange,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const form = useForm<CustomerValues>({
    resolver: zodResolver(customerSchema),
    defaultValues: { name: '' },
  })
  const create = useMutation(createCustomerMutation())

  const submit = form.handleSubmit(async (values) => {
    try {
      const customer = await create.mutateAsync({ body: values })
      await invalidate(queryClient, 'listCustomers')
      toast.success(`${customer.name} added.`)
      onOpenChange(false)
      form.reset()
      await navigate({ to: '/customers/$customerId', params: { customerId: customer.id } })
    } catch (error) {
      showFormError(form, error, 'name')
    }
  })

  return (
    <FormDialog
      open={open}
      onOpenChange={(next) => {
        onOpenChange(next)
        if (!next) form.reset()
      }}
      title="New customer"
      description="A client company. Add its contacts and projects next."
      submitLabel="Add customer"
      pending={create.isPending}
      onSubmit={() => void submit()}
    >
      <FormField control={form.control} name="name" label="Company name" autoComplete="organization" />
    </FormDialog>
  )
}
