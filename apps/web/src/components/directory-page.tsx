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
import { type RowAction, RowActions } from '@/components/row-actions'
import { StatusPill } from '@/components/status-pill'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useSetListSearch } from '@/hooks/use-list-search'
import { errorMessage } from '@/lib/api/client'
import { invalidate } from '@/lib/api/queries'
import { showFormError } from '@/lib/forms'
import { type ListSearch, listQuery, PAGE_SIZE } from '@/lib/list-search'
import { localName } from '@/lib/catalogue'
import { arabicNameField, nameField, optionalText } from '@/lib/validation'

type Entry = {
  id: string
  name: string
  is_active: boolean
  description?: string
  name_ar?: string
  sort_order?: number
}
export type EntryInput = { name: string; description?: string; name_ar?: string; sort_order?: number }
export type EntryChanges = Partial<EntryInput> & { is_active?: boolean }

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
  /** The number column, such as people or tickets. */
  countLabel: string
  countOf: (entry: T) => number
  withDescription?: boolean
  /** Ask for an Arabic name and a place in the list too. */
  bilingual?: boolean
  /** Queries to load again after a change. */
  queries: readonly string[]
  search: ListSearch
  entries: UseQueryResult<{ items: T[]; total: number }, unknown>
  canCreate: boolean
  canUpdate: boolean
  create: (body: EntryInput) => Promise<unknown>
  update: (id: string, body: EntryChanges) => Promise<unknown>
  /** Offered for entries whose count is zero. */
  remove?: (id: string) => Promise<unknown>
  renderName?: (entry: T) => ReactNode
}

/** A searchable list of named records, such as departments, teams or categories. */
export function DirectoryPage<T extends Entry>(props: DirectoryPageProps<T>) {
  const { title, text, countLabel, countOf, entries, canCreate, canUpdate, remove } = props
  const query = listQuery(props.search)
  const queryClient = useQueryClient()
  const setSearch = useSetListSearch()
  const onSearch = useCallback((text: string) => setSearch({ search: text || undefined }), [setSearch])
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<T | null>(null)
  const [deactivating, setDeactivating] = useState<T | null>(null)
  const [removing, setRemoving] = useState<T | null>(null)

  async function setActive(entry: T, isActive: boolean) {
    const name = localName(entry)
    await change(
      () => props.update(entry.id, { is_active: isActive }),
      isActive ? t('{{name}} reactivated.', { name }) : t('{{name}} deactivated.', { name }),
    )
  }

  /** Runs a change, loads the lists again and says what happened. */
  async function change(run: () => Promise<unknown>, done: string) {
    try {
      await run()
      await invalidate(queryClient, ...props.queries)
      toast.success(done)
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  function actions(entry: T) {
    const list: RowAction[] = []
    if (canUpdate) {
      list.push(
        { label: t('Edit'), onSelect: () => setEditing(entry) },
        entry.is_active
          ? { label: t('Deactivate'), destructive: true, onSelect: () => setDeactivating(entry) }
          : { label: t('Reactivate'), onSelect: () => void setActive(entry, true).catch(() => {}) },
      )
    }
    if (remove && countOf(entry) === 0) {
      list.push({ label: t('Delete'), destructive: true, onSelect: () => setRemoving(entry) })
    }
    return list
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
                <TableHead className="hidden text-end sm:table-cell">{countLabel}</TableHead>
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
                    <p className="truncate font-medium">{props.renderName?.(entry) ?? localName(entry)}</p>
                    {detail(entry) && (
                      <p className="truncate text-xs text-muted-foreground"><bdi>{detail(entry)}</bdi></p>
                    )}
                    <p className="text-xs text-muted-foreground sm:hidden">
                      {countLabel}: {countOf(entry)}
                    </p>
                  </TableCell>
                  <TableCell className="hidden text-end tabular-nums sm:table-cell">{countOf(entry)}</TableCell>
                  <TableCell>
                    <StatusPill active={entry.is_active} />
                  </TableCell>
                  <TableCell>
                    <RowActions label={localName(entry)} actions={actions(entry)} />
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
          bilingual={props.bilingual}
          queries={props.queries}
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
          bilingual={props.bilingual}
          queries={props.queries}
          onSave={(body) => props.update(editing.id, body)}
          onClose={() => setEditing(null)}
        />
      )}
      <ConfirmDialog
        open={deactivating !== null}
        onOpenChange={(open) => !open && setDeactivating(null)}
        title={t('Deactivate {{name}}?', { name: deactivating ? localName(deactivating) : '' })}
        description={t('It can no longer be chosen for new work. Existing records keep it. You can reactivate it later.')}
        confirmLabel={t('Deactivate')}
        destructive
        onConfirm={() => (deactivating ? setActive(deactivating, false) : Promise.resolve())}
      />
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
        title={t('Delete {{name}}?', { name: removing ? localName(removing) : '' })}
        description={t('Nothing uses it. This cannot be undone.')}
        confirmLabel={t('Delete')}
        destructive
        onConfirm={async () => {
          if (removing && remove) {
            await change(() => remove(removing.id), t('{{name}} deleted.', { name: localName(removing) }))
          }
        }}
      />
    </>
  )
}

/** The second line of a row: the description, or the name in the other language. */
function detail(entry: Entry): string | undefined {
  if (entry.name_ar) return localName(entry) === entry.name ? entry.name_ar : entry.name
  return entry.description
}

const MAX_SORT_ORDER = 9999 // same limit as the API
const entrySchema = z.object({
  name: nameField,
  description: optionalText(2000, t('Description')),
  name_ar: z.string(),
  sort_order: z
    .string()
    .trim()
    .refine(
      (v) => /^\d+$/.test(v) && Number(v) <= MAX_SORT_ORDER,
      t('Use a whole number from 0 to {{max}}.', { max: MAX_SORT_ORDER }),
    ),
})
const bilingualSchema = entrySchema.extend({ name_ar: arabicNameField })
type EntryValues = z.infer<typeof entrySchema>

/** Mounted only while open, so each opening starts from the saved values. */
function EntryDialog({
  title,
  submitLabel,
  entry,
  withDescription = false,
  bilingual = false,
  queries,
  onSave,
  onClose,
}: {
  title: string
  submitLabel: string
  entry?: Entry
  withDescription?: boolean
  bilingual?: boolean
  queries: readonly string[]
  onSave: (body: EntryInput) => Promise<unknown>
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const form = useForm<EntryValues>({
    resolver: zodResolver(bilingual ? bilingualSchema : entrySchema),
    defaultValues: {
      name: entry?.name ?? '',
      description: entry?.description ?? '',
      name_ar: entry?.name_ar ?? '',
      sort_order: String(entry?.sort_order ?? 0),
    },
  })

  const submit = form.handleSubmit(async ({ name, description, name_ar, sort_order }) => {
    try {
      await onSave({
        name,
        ...(withDescription && { description }),
        ...(bilingual && { name_ar, sort_order: Number(sort_order) }),
      })
      await invalidate(queryClient, ...queries)
      toast.success(t('{{name}} saved.', { name: localName({ name, name_ar }) }))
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
      <FormField control={form.control} name="name" label={bilingual ? t('English name') : t('Name')} autoComplete="off" />
      {bilingual && (
        <>
          <FormField control={form.control} name="name_ar" label={t('Arabic name')} dir="rtl" lang="ar" autoComplete="off" />
          <FormField
            control={form.control}
            name="sort_order"
            label={t('Order')}
            inputMode="numeric"
            autoComplete="off"
            description={t('Lower numbers come first. Equal numbers are sorted by name.')}
          />
        </>
      )}
      {withDescription && (
        <TextareaField control={form.control} name="description" label={t('Description (optional)')} rows={3} />
      )}
    </FormDialog>
  )
}
