import { zodResolver } from '@hookform/resolvers/zod'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { Plus } from 'lucide-react'
import { useCallback, useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { FormDialog } from '@/components/form-dialog'
import { FormField } from '@/components/form-field'
import { ListToolbar, SearchInput } from '@/components/list-toolbar'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { PaginationBar } from '@/components/pagination-bar'
import { RadioCard } from '@/components/radio-card'
import { type RowAction, RowActions } from '@/components/row-actions'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useSetListSearch } from '@/hooks/use-list-search'
import { errorMessage } from '@/lib/api/client'
import type { TagOut } from '@/lib/api/gen'
import {
  createTagMutation,
  deleteTagMutation,
  listTagUsageOptions,
  mergeTagMutation,
  renameTagMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { can } from '@/lib/auth'
import { showFormError } from '@/lib/forms'
import { guardPage } from '@/lib/guards'
import { t } from '@/lib/i18n'
import { listSearchSchema, PAGE_SIZE } from '@/lib/list-search'
import { cleanTag } from '@/lib/tickets'

export const Route = createFileRoute('/_app/settings/tags')({
  validateSearch: listSearchSchema.pick({ page: true, search: true }),
  beforeLoad: guardPage('/settings/tags'),
  component: TagsPage,
})

/** Lists and tickets that show tags load them again after a change. */
const TAG_QUERIES = ['listTagUsage', 'listTags', 'getTicket', 'getHistory', 'listTickets'] as const

type Open = { dialog: 'create' } | { dialog: 'rename' | 'merge' | 'delete'; tag: TagOut }

function TagsPage() {
  const { user } = Route.useRouteContext()
  const { page = 1, search = '' } = Route.useSearch()
  const queryClient = useQueryClient()
  const setSearch = useSetListSearch()
  const onSearch = useCallback((text: string) => setSearch({ search: text || undefined }), [setSearch])
  const tags = useQuery({
    ...listTagUsageOptions({ query: { page, page_size: PAGE_SIZE, search } }),
    placeholderData: keepPreviousData,
  })
  const remove = useMutation(deleteTagMutation())
  const [open, setOpen] = useState<Open | null>(null)
  const close = () => setOpen(null)
  const canCreate = can(user, 'ticket_setup', 'create')
  const deleting = open?.dialog === 'delete' ? open.tag : null

  function actions(tag: TagOut): RowAction[] {
    const list: RowAction[] = []
    if (can(user, 'ticket_setup', 'update')) {
      list.push(
        { label: t('Rename'), onSelect: () => setOpen({ dialog: 'rename', tag }) },
        { label: t('Merge'), onSelect: () => setOpen({ dialog: 'merge', tag }) },
      )
    }
    if (can(user, 'ticket_setup', 'delete')) {
      list.push({ label: t('Delete'), destructive: true, onSelect: () => setOpen({ dialog: 'delete', tag }) })
    }
    return list
  }

  async function deleteTag(tag: TagOut) {
    try {
      await remove.mutateAsync({ path: { tag_id: tag.id } })
      await invalidate(queryClient, ...TAG_QUERIES)
      toast.success(t('{{name}} deleted.', { name: tag.name }))
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <>
      <PageHeader
        title={t('Tags')}
        description={t('Short words staff put on tickets. Merge two tags that mean the same.')}
        actions={
          canCreate && (
            <Button onClick={() => setOpen({ dialog: 'create' })}>
              <Plus aria-hidden />
              {t('New tag')}
            </Button>
          )
        }
      />
      <ListToolbar>
        <SearchInput label={t('Search tags')} value={search} onChange={onSearch} />
      </ListToolbar>
      {tags.isPending ? (
        <ListSkeleton />
      ) : tags.isError ? (
        <ErrorState message={errorMessage(tags.error)} onRetry={() => void tags.refetch()} />
      ) : tags.data.items.length === 0 ? (
        <EmptyState
          title={search ? t('No tags match your search') : t('No tags yet')}
          description={search ? t('Try another word.') : t('A tag also appears here when staff type it on a ticket.')}
        />
      ) : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t('Name')}</TableHead>
                <TableHead className="text-end">{t('Tickets')}</TableHead>
                <TableHead className="w-0">
                  <span className="sr-only">{t('Actions')}</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {tags.data.items.map((tag) => (
                <TableRow key={tag.id}>
                  <TableCell className="w-full max-w-0">
                    <p className="truncate font-medium">
                      <bdi>{tag.name}</bdi>
                    </p>
                  </TableCell>
                  <TableCell className="text-end tabular-nums">{tag.tickets}</TableCell>
                  <TableCell>
                    <RowActions label={tag.name} actions={actions(tag)} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      {tags.data && (
        <PaginationBar
          page={page}
          pageSize={PAGE_SIZE}
          total={tags.data.total}
          onPage={(next) => setSearch({ page: next })}
        />
      )}
      {open?.dialog === 'create' && <TagNameDialog onClose={close} />}
      {open?.dialog === 'rename' && <TagNameDialog tag={open.tag} onClose={close} />}
      {open?.dialog === 'merge' && <MergeTagDialog tag={open.tag} onClose={close} />}
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(next) => !next && close()}
        title={t('Delete {{name}}?', { name: deleting?.name ?? '' })}
        description={t('It is taken off every ticket that has it ({{count}}). This cannot be undone.', {
          count: deleting?.tickets ?? 0,
        })}
        confirmLabel={t('Delete')}
        destructive
        onConfirm={() => (deleting ? deleteTag(deleting) : Promise.resolve())}
      />
    </>
  )
}

const nameSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, t('Name is required.'))
    .max(50, t('{{label}} must be at most {{max}} characters.', { label: t('Name'), max: 50 })),
})

/** Adds a tag, or renames the one given. Mounted only while open. */
function TagNameDialog({ tag, onClose }: { tag?: TagOut; onClose: () => void }) {
  const queryClient = useQueryClient()
  const create = useMutation(createTagMutation())
  const rename = useMutation(renameTagMutation())
  const form = useForm({ resolver: zodResolver(nameSchema), defaultValues: { name: tag?.name ?? '' } })

  const submit = form.handleSubmit(async (body) => {
    try {
      const saved = await (tag
        ? rename.mutateAsync({ path: { tag_id: tag.id }, body })
        : create.mutateAsync({ body }))
      await invalidate(queryClient, ...TAG_QUERIES)
      toast.success(t('{{name}} saved.', { name: saved.name }))
      onClose()
    } catch (error) {
      showFormError(form, error, 'name')
    }
  })

  return (
    <FormDialog
      open
      onOpenChange={(next) => !next && onClose()}
      title={tag ? t('Rename tag') : t('New tag')}
      submitLabel={tag ? t('Save') : t('Add tag')}
      pending={form.formState.isSubmitting}
      onSubmit={() => void submit()}
    >
      <FormField
        control={form.control}
        name="name"
        label={t('Name')}
        autoComplete="off"
        description={t('Tags are kept in small letters.')}
      />
    </FormDialog>
  )
}

/** Picks the tag that stays. The other one is removed and its tickets move over. */
function MergeTagDialog({ tag, onClose }: { tag: TagOut; onClose: () => void }) {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [target, setTarget] = useState<TagOut | null>(null)
  const merge = useMutation(mergeTagMutation())
  const found = useQuery({
    ...listTagUsageOptions({ query: { page: 1, page_size: PAGE_SIZE, search: cleanTag(search) } }),
    placeholderData: keepPreviousData,
  })
  const others = (found.data?.items ?? []).filter((other) => other.id !== tag.id)

  async function run() {
    if (!target) return void toast.error(t('Choose the tag to keep.'))
    try {
      await merge.mutateAsync({ path: { tag_id: tag.id }, body: { target_id: target.id } })
      await invalidate(queryClient, ...TAG_QUERIES)
      toast.success(t('{{from}} merged into {{into}}.', { from: tag.name, into: target.name }))
      onClose()
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <FormDialog
      open
      onOpenChange={(next) => !next && onClose()}
      title={t('Merge tag {{name}}', { name: tag.name })}
      description={t('Choose the tag to keep. Tickets with {{name}} get that tag, and {{name}} is removed. This cannot be undone.', {
        name: tag.name,
      })}
      submitLabel={t('Merge')}
      pending={merge.isPending}
      onSubmit={() => void run()}
    >
      <SearchInput label={t('Search tags')} value={search} onChange={setSearch} />
      {found.isPending ? (
        <ListSkeleton rows={3} />
      ) : found.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(found.error)}
        </p>
      ) : others.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t('No other tag matches.')}</p>
      ) : (
        <div role="radiogroup" aria-label={t('Tag to keep')} className="grid max-h-72 gap-1.5 overflow-y-auto p-0.5">
          {others.map((other) => (
            <RadioCard
              key={other.id}
              name="merge-tag"
              value={other.id}
              checked={target?.id === other.id}
              onSelect={() => setTarget(other)}
            >
              <span className="min-w-0 flex-1 truncate font-medium">
                <bdi>{other.name}</bdi>
              </span>
              <span className="text-xs text-muted-foreground tabular-nums">
                {t('{{count}} tickets', { count: other.tickets })}
              </span>
            </RadioCard>
          ))}
        </div>
      )}
    </FormDialog>
  )
}
