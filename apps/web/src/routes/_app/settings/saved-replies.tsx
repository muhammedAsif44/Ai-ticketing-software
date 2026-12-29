import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { ConfirmDialog } from '@/components/confirm-dialog'
import { FormDialog } from '@/components/form-dialog'
import { FormField, TextareaField } from '@/components/form-field'
import { EmptyState, ErrorState, ListSkeleton, PageHeader } from '@/components/page'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { errorMessage } from '@/lib/api/client'
import type { SavedReplyOut } from '@/lib/api/gen'
import {
  createSavedReplyMutation,
  deleteSavedReplyMutation,
  listSavedRepliesOptions,
  updateSavedReplyMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { can } from '@/lib/auth'
import { showFormError } from '@/lib/forms'
import { guardPage } from '@/lib/guards'

export const Route = createFileRoute('/_app/settings/saved-replies')({
  beforeLoad: guardPage('/settings/saved-replies'),
  component: SavedRepliesPage,
})

const schema = z.object({
  title: z.string().trim().min(1, 'Title is required.').max(200, 'Title must be at most 200 characters.'),
  body: z.string().trim().min(1, 'Text is required.').max(20000, 'Text must be at most 20,000 characters.'),
  is_shared: z.boolean(),
})
type Values = z.infer<typeof schema>

function SavedRepliesPage() {
  const replies = useQuery(listSavedRepliesOptions())
  const [editing, setEditing] = useState<SavedReplyOut | 'new' | null>(null)
  const [deleting, setDeleting] = useState<SavedReplyOut | null>(null)
  const queryClient = useQueryClient()
  const remove = useMutation(deleteSavedReplyMutation())

  async function deleteReply(reply: SavedReplyOut) {
    try {
      await remove.mutateAsync({ path: { reply_id: reply.id } })
      await invalidate(queryClient, 'listSavedReplies')
      toast.success('Saved reply deleted.')
    } catch (error) {
      toast.error(errorMessage(error))
      throw error
    }
  }

  return (
    <>
      <PageHeader
        title="Saved replies"
        description="Answers you use often. Insert them from the reply box on any ticket."
        actions={
          <Button onClick={() => setEditing('new')}>
            <Plus aria-hidden />
            New saved reply
          </Button>
        }
      />
      {replies.isPending ? (
        <ListSkeleton rows={3} />
      ) : replies.isError ? (
        <ErrorState message={errorMessage(replies.error)} onRetry={() => void replies.refetch()} />
      ) : replies.data.length === 0 ? (
        <EmptyState title="No saved replies yet" description="Add one to answer common questions faster." />
      ) : (
        <ul className="grid gap-3" aria-label="Saved replies">
          {replies.data.map((r) => (
            <li key={r.id} className="rounded-xl border bg-card p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="font-medium break-words">{r.title}</p>
                  <p className="text-xs text-muted-foreground">
                    {r.is_shared ? 'Shared with all staff' : 'Only you'} · by {r.author.full_name}
                  </p>
                </div>
                {r.can_edit && (
                  <div className="flex gap-2">
                    <Button variant="outline" size="sm" onClick={() => setEditing(r)}>
                      Edit
                    </Button>
                    <Button variant="outline" size="sm" onClick={() => setDeleting(r)}>
                      Delete
                    </Button>
                  </div>
                )}
              </div>
              <p className="mt-2 line-clamp-3 text-sm whitespace-pre-wrap text-muted-foreground">{r.body}</p>
            </li>
          ))}
        </ul>
      )}
      <ReplyDialog reply={editing} onClose={() => setEditing(null)} />
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={`Delete "${deleting?.title ?? ''}"?`}
        description="It is removed for everyone who uses it. Tickets keep the replies already sent."
        confirmLabel="Delete"
        destructive
        onConfirm={() => (deleting ? deleteReply(deleting) : Promise.resolve())}
      />
    </>
  )
}

function ReplyDialog({ reply, onClose }: { reply: SavedReplyOut | 'new' | null; onClose: () => void }) {
  const queryClient = useQueryClient()
  const create = useMutation(createSavedReplyMutation())
  const update = useMutation(updateSavedReplyMutation())
  const form = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { title: '', body: '', is_shared: false } })
  const existing = reply !== null && reply !== 'new' ? reply : null
  const { user } = Route.useRouteContext()
  const canShare = can(user, 'settings', 'update')

  useEffect(() => {
    if (reply === null) return
    form.reset(
      existing
        ? { title: existing.title, body: existing.body, is_shared: existing.is_shared }
        : { title: '', body: '', is_shared: false },
    )
  }, [reply, existing, form])

  const submit = form.handleSubmit(async (values) => {
    try {
      if (existing) await update.mutateAsync({ path: { reply_id: existing.id }, body: values })
      else await create.mutateAsync({ body: values })
      await invalidate(queryClient, 'listSavedReplies')
      toast.success('Saved reply saved.')
      onClose()
    } catch (error) {
      showFormError(form, error)
    }
  })

  return (
    <FormDialog
      open={reply !== null}
      onOpenChange={(open) => !open && onClose()}
      title={existing ? 'Edit saved reply' : 'New saved reply'}
      submitLabel="Save"
      pending={create.isPending || update.isPending}
      onSubmit={() => void submit()}
      wide
    >
      <FormField control={form.control} name="title" label="Title" placeholder="For example: Password reset steps" />
      <TextareaField control={form.control} name="body" label="Text" rows={8} />
      {/* Shared replies speak for the team: the API asks for the right to change settings. */}
      {canShare ? (
        <Controller
          control={form.control}
          name="is_shared"
          render={({ field }) => (
            <label className="flex min-h-10 cursor-pointer items-center gap-3 text-sm">
              <Checkbox checked={field.value} onCheckedChange={(checked) => field.onChange(checked)} />
              Share with all staff
            </label>
          )}
        />
      ) : (
        <p className="text-sm text-muted-foreground">
          Only you will see this reply. To share one with the whole team, ask someone who may change settings.
        </p>
      )}
    </FormDialog>
  )
}
