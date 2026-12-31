import { zodResolver } from '@hookform/resolvers/zod'
import { useQueryClient, type UseQueryResult } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { type ReactNode, useCallback, useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { FormDialog } from '@/components/form-dialog'
import { FormField, TextareaField } from '@/components/form-field'
import { ListToolbar, SearchInput, StatusFilter } from '@/components/list-toolbar'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { PaginationBar } from '@/components/pagination-bar'
import { RowActions } from '@/components/row-actions'
import { StatusPill } from '@/components/status-pill'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useSetListSearch } from '@/hooks/use-list-search'
import { errorMessage } from '@/lib/api/client'
import type { EntryOut } from '@/lib/api/gen'
import { invalidate } from '@/lib/api/queries'
import { showFormError } from '@/lib/forms'
import { type ListSearch, listQuery, PAGE_SIZE } from '@/lib/list-search'
import { ORGANISATION_QUERIES } from '@/lib/organisation'
import { nameField, optionalText } from '@/lib/validation'

type Entry = EntryOut & { description?: string }
type EntryBody = { name?: string; description?: string; is_active?: boolean }

export type DirectoryPageProps<T extends Entry> = {
  title: string
  description: string
  /** One of them, in lower case: "department". */
  noun: string
  /** Column of people counts: "People" or "Members". */
  peopleLabel: string
  withDescription?: boolean
  search: ListSearch
  entries: UseQueryResult<{ items: T[]; total: number }, unknown>
  canCreate: boolean
  canUpdate: boolean
  create: (body: { name: string; description?: string }) => Promise<unknown>
  update: (id: string, body: EntryBody) => Promise<unknown>
  renderName?: (entry: T) => ReactNode
}

/** A searchable list of named records: departments, locations and teams. */
export function DirectoryPage<T extends Entry>(props: DirectoryPageProps<T>) {
  const { title, noun, peopleLabel, entries, canCreate, canUpdate } = props
  const query = listQuery(props.search)
  const queryClient = useQueryClient()
  const setSearch = useSetListSearch()
  const onSearch = useCallback((text: string) => setSearch({ search: text || undefined }), [setSearch])
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<T | null>(null)
  const [deactivating, setDeactivating] = useState<T | null>(null)
  const plural = title.toLowerCase()

  async function setActive(entry: T, isActive: boolean) {
    try {
      await props.update(entry.id, { is_active: isActive })
      await invalidate(queryClient, ...ORGANISATION_QUERIES)
      toast.success(`${entry.name} ${isActive ? 'reactivated' : 'deactivated'}.`)
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  function actions(entry: T) {
    if (!canUpdate) return []
    return [
      { label: 'Edit', onSelect: () => setEditing(entry) },
      entry.is_active
        ? { label: 'Deactivate', destructive: true, onSelect: () => setDeactivating(entry) }
        : { label: 'Reactivate', onSelect: () => void setActive(entry, true).catch(() => {}) },
    ]
  }

  return (
    <>
      <PageHeader
        title={title}
        description={props.description}
        actions={
          canCreate && (
            <Button onClick={() => setCreating(true)}>
              <Plus aria-hidden />
              New {noun}
            </Button>
          )
        }
      />
      <ListToolbar>
        <SearchInput label={`Search ${plural}`} value={query.search} onChange={onSearch} />
        <StatusFilter
          value={query.status}
          onChange={(status) => setSearch({ status: status === 'active' ? undefined : status })}
        />
      </ListToolbar>

      {entries.isPending ? (
        <ListSkeleton />
      ) : entries.isError ? (
        <ErrorState message={errorMessage(entries.error)} onRetry={() => void entries.refetch()} />
      ) : entries.data.items.length === 0 ? (
        <EmptyState
          title={query.search ? `No ${plural} match "${query.search}"` : `No ${plural} yet`}
          description={
            query.search
              ? 'Try another name, or change the status filter.'
              : canCreate
                ? `Add the first one with New ${noun}.`
                : undefined
          }
        />
      ) : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead className="hidden text-right sm:table-cell">{peopleLabel}</TableHead>
                <TableHead className="w-0">Status</TableHead>
                <TableHead className="w-0">
                  <span className="sr-only">Actions</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {entries.data.items.map((entry) => (
                <TableRow key={entry.id}>
                  <TableCell className="max-w-0 w-full">
                    <p className="truncate font-medium">{props.renderName?.(entry) ?? entry.name}</p>
                    {entry.description && (
                      <p className="truncate text-xs text-muted-foreground">{entry.description}</p>
                    )}
                    <p className="text-xs text-muted-foreground sm:hidden">
                      {peopleLabel}: {entry.people}
                    </p>
                  </TableCell>
                  <TableCell className="hidden text-right tabular-nums sm:table-cell">{entry.people}</TableCell>
                  <TableCell>
                    <StatusPill active={entry.is_active} />
                  </TableCell>
                  <TableCell>
                    <RowActions label={entry.name} actions={actions(entry)} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {entries.data && (
        <PaginationBar
          page={query.page}
          pageSize={PAGE_SIZE}
          total={entries.data.total}
          onPage={(page) => setSearch({ page })}
        />
      )}
      {creating && (
        <EntryDialog
          title={`New ${noun}`}
          submitLabel={`Add ${noun}`}
          withDescription={props.withDescription}
          onSave={props.create}
          onClose={() => setCreating(false)}
        />
      )}
      {editing && (
        <EntryDialog
          title={`Edit ${noun}`}
          submitLabel="Save"
          entry={editing}
          withDescription={props.withDescription}
          onSave={(body) => props.update(editing.id, body)}
          onClose={() => setEditing(null)}
        />
      )}
      <ConfirmDialog
        open={deactivating !== null}
        onOpenChange={(open) => !open && setDeactivating(null)}
        title={`Deactivate ${deactivating?.name ?? ''}?`}
        description="It can no longer be chosen for new work. Existing records keep it. You can reactivate it later."
        confirmLabel="Deactivate"
        destructive
        onConfirm={() => (deactivating ? setActive(deactivating, false) : Promise.resolve())}
      />
    </>
  )
}

const entrySchema = z.object({ name: nameField, description: optionalText(2000, 'Description') })
type EntryValues = z.infer<typeof entrySchema>

/** Mounted only while open, so each opening starts from the saved values. */
function EntryDialog({
  title,
  submitLabel,
  entry,
  withDescription = false,
  onSave,
  onClose,
}: {
  title: string
  submitLabel: string
  entry?: Entry
  withDescription?: boolean
  onSave: (body: { name: string; description?: string }) => Promise<unknown>
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const form = useForm<EntryValues>({
    resolver: zodResolver(entrySchema),
    defaultValues: { name: entry?.name ?? '', description: entry?.description ?? '' },
  })

  const submit = form.handleSubmit(async ({ name, description }) => {
    try {
      await onSave(withDescription ? { name, description } : { name })
      await invalidate(queryClient, ...ORGANISATION_QUERIES)
      toast.success(`${name} saved.`)
      onClose()
    } catch (error) {
      showFormError(form, error, 'name')
    }
  })

  return (
    <FormDialog
      open
      onOpenChange={(open) => !open && onClose()}
      title={title}
      submitLabel={submitLabel}
      pending={form.formState.isSubmitting}
      onSubmit={() => void submit()}
    >
      <FormField control={form.control} name="name" label="Name" autoComplete="off" />
      {withDescription && (
        <TextareaField control={form.control} name="description" label="Description (optional)" rows={3} />
      )}
    </FormDialog>
  )
}
