import { t } from '@/lib/i18n'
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

export type DirectoryText = {
  search: string
  create: string
  add: string
  edit: string
  empty: string
  noMatch: string
  addFirst: string
}

export type DirectoryPageProps<T extends Entry> = {
  title: string
  description: string
    /** Wording that names the records, written out so each language can be correct. */
  text: DirectoryText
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
  const { title, text, peopleLabel, entries, canCreate, canUpdate } = props
  const query = listQuery(props.search)
  const queryClient = useQueryClient()
  const setSearch = useSetListSearch()
  const onSearch = useCallback((text: string) => setSearch({ search: text || undefined }), [setSearch])
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<T | null>(null)
  const [deactivating, setDeactivating] = useState<T | null>(null)
  

  async function setActive(entry: T, isActive: boolean) {
    try {
      await props.update(entry.id, { is_active: isActive })
      await invalidate(queryClient, ...ORGANISATION_QUERIES)
      toast.success(isActive ? t('{{name}} reactivated.', { name: entry.name }) : t('{{name}} deactivated.', { name: entry.name }))
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  function actions(entry: T) {
    if (!canUpdate) return []
    return [
      { label: t('Edit'), onSelect: () => setEditing(entry) },
      entry.is_active
        ? { label: t('Deactivate'), destructive: true, onSelect: () => setDeactivating(entry) }
        : { label: t('Reactivate'), onSelect: () => void setActive(entry, true).catch(() => {}) },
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
              {text.create}
            </Button>
          )
        }
      />
      <ListToolbar>
        <SearchInput label={text.search} value={query.search} onChange={onSearch} />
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
          title={query.search ? text.noMatch : text.empty}
          description={
            query.search
              ? t('Try another name, or change the status filter.')
              : canCreate
                ? text.addFirst
                : undefined
          }
        />
      ) : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t('Name')}</TableHead>
                <TableHead className="hidden text-end sm:table-cell">{peopleLabel}</TableHead>
                <TableHead className="w-0">{t('Status')}</TableHead>
                <TableHead className="w-0">
                  <span className="sr-only">{t('Actions')}</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {entries.data.items.map((entry) => (
                <TableRow key={entry.id}>
                  <TableCell className="max-w-0 w-full">
                    <p className="truncate font-medium">{props.renderName?.(entry) ?? entry.name}</p>
                    {entry.description && (
                      <p className="truncate text-xs text-muted-foreground"><bdi>{entry.description}</bdi></p>
                    )}
                    <p className="text-xs text-muted-foreground sm:hidden">
                      {peopleLabel}: {entry.people}
                    </p>
                  </TableCell>
                  <TableCell className="hidden text-end tabular-nums sm:table-cell">{entry.people}</TableCell>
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
          title={text.create}
          submitLabel={text.add}
          withDescription={props.withDescription}
          onSave={props.create}
          onClose={() => setCreating(false)}
        />
      )}
      {editing && (
        <EntryDialog
          title={text.edit}
          submitLabel={t('Save')}
          entry={editing}
          withDescription={props.withDescription}
          onSave={(body) => props.update(editing.id, body)}
          onClose={() => setEditing(null)}
        />
      )}
      <ConfirmDialog
        open={deactivating !== null}
        onOpenChange={(open) => !open && setDeactivating(null)}
        title={t('Deactivate {{name}}?', { name: deactivating?.name ?? '' })}
        description={t('It can no longer be chosen for new work. Existing records keep it. You can reactivate it later.')}
        confirmLabel={t('Deactivate')}
        destructive
        onConfirm={() => (deactivating ? setActive(deactivating, false) : Promise.resolve())}
      />
    </>
  )
}

const entrySchema = z.object({ name: nameField, description: optionalText(2000, t('Description')) })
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
      toast.success(t('{{name}} saved.', { name }))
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
      <FormField control={form.control} name="name" label={t('Name')} autoComplete="off" />
      {withDescription && (
        <TextareaField control={form.control} name="description" label={t('Description (optional)')} rows={3} />
      )}
    </FormDialog>
  )
}
