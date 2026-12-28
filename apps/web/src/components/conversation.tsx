import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AtSign, Eye, Lock, MessageSquareText, Paperclip, PenLine, Send, X } from 'lucide-react'
import { type ChangeEvent, type KeyboardEvent, useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'
import { errorMessage } from '@/lib/api/client'
import {
  type CurrentUser,
  getAttachmentLink,
  heartbeat,
  leaveTicket,
  type MessageOut,
  type MessageVisibility,
  type TicketDetail,
} from '@/lib/api/gen'
import {
  addMessageMutation,
  listMentionableOptions,
  listMessagesOptions,
  listSavedRepliesOptions,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { can } from '@/lib/auth'
import { FILE_ACCEPT, formatDateTime, formatSize, MAX_FILE_BYTES, MAX_FILES } from '@/lib/tickets'
import { cn } from '@/lib/utils'

/** Replies and internal notes, oldest first, with the reply box under them. */
export function Conversation({ ticket, user }: { ticket: TicketDetail; user: CurrentUser }) {
  const messages = useQuery(listMessagesOptions({ path: { ticket_id: ticket.id } }))
  const staff = user.role !== 'CUSTOMER'
  const [replying, setReplying] = useState(false)

  return (
    <section aria-labelledby="conversation-heading" className="space-y-4">
      <h2 id="conversation-heading" className="text-sm font-medium text-muted-foreground">
        Conversation
      </h2>
      {staff && <PresenceBanner ticketId={ticket.id} replying={replying} />}
      {messages.isPending ? (
        <div className="space-y-3" aria-busy="true" aria-label="Loading">
          <Skeleton className="h-24 w-full rounded-xl" />
          <Skeleton className="h-24 w-full rounded-xl" />
        </div>
      ) : messages.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(messages.error)}
        </p>
      ) : messages.data.length === 0 ? (
        <p className="rounded-xl border border-dashed bg-card px-4 py-6 text-center text-sm text-muted-foreground">
          No replies yet.
        </p>
      ) : (
        <ol className="space-y-3">
          {messages.data.map((m) => (
            <MessageItem key={m.id} message={m} />
          ))}
        </ol>
      )}
      {ticket.merged_into ? (
        <p className="text-sm text-muted-foreground">
          This ticket was merged. Reply on {ticket.merged_into.number}.
        </p>
      ) : (
        can(user, 'tickets', 'create') && (
          <Composer ticket={ticket} user={user} onTyping={setReplying} />
        )
      )}
    </section>
  )
}

function MessageItem({ message }: { message: MessageOut }) {
  const note = message.visibility === 'INTERNAL'
  return (
    <li
      className={cn(
        'rounded-xl border p-4',
        note
          ? 'border-amber-300 bg-amber-50 dark:border-amber-500/40 dark:bg-amber-500/10'
          : 'bg-card',
      )}
    >
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
        <span className="font-medium">{message.author.full_name}</span>
        <span className="text-xs text-muted-foreground">
          {message.from_staff ? 'Support team' : 'Customer'}
        </span>
        {note && (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2 py-0.5 text-xs font-medium text-amber-900 dark:text-amber-200">
            <Lock className="size-3" aria-hidden />
            Internal note: staff only
          </span>
        )}
        <time dateTime={message.created_at} className="ml-auto text-xs text-muted-foreground">
          {formatDateTime(message.created_at)}
        </time>
      </div>
      <p className="mt-2 text-sm leading-relaxed break-words whitespace-pre-wrap">{message.body}</p>
      {message.mentions.length > 0 && (
        <p className="mt-2 text-xs text-muted-foreground">
          Mentioned: {message.mentions.map((p) => p.full_name).join(', ')}
        </p>
      )}
      {message.attachments.length > 0 && (
        <ul className="mt-3 flex flex-wrap gap-2" aria-label="Files">
          {message.attachments.map((a) => (
            <li key={a.id}>
              <FileButton id={a.id} name={a.file_name} size={a.size_bytes} />
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}

/** Asks the API for a one-minute link (it checks access first), then downloads. */
function FileButton({ id, name, size }: { id: string; name: string; size: number }) {
  const [pending, setPending] = useState(false)
  async function download() {
    setPending(true)
    try {
      const { data } = await getAttachmentLink({ path: { attachment_id: id } })
      window.location.assign(data.url)
    } catch (error) {
      toast.error(errorMessage(error))
    } finally {
      setPending(false)
    }
  }
  return (
    <Button
      variant="outline"
      size="sm"
      className="h-9 max-w-64"
      disabled={pending}
      onClick={() => void download()}
      aria-label={`Download ${name}, ${formatSize(size)}`}
    >
      <Paperclip aria-hidden />
      <span className="truncate">{name}</span>
      <span className="text-xs text-muted-foreground">{formatSize(size)}</span>
    </Button>
  )
}

function Composer({
  ticket,
  user,
  onTyping,
}: {
  ticket: TicketDetail
  user: CurrentUser
  onTyping: (typing: boolean) => void
}) {
  const staff = user.role !== 'CUSTOMER'
  const canNote = staff && can(user, 'internal_notes', 'create')
  const queryClient = useQueryClient()
  const send = useMutation(addMessageMutation())
  const [visibility, setVisibility] = useState<MessageVisibility>('PUBLIC')
  const [body, setBody] = useState('')
  const [files, setFiles] = useState<File[]>([])
  const [mentions, setMentions] = useState<{ id: string; name: string }[]>([])
  const textRef = useRef<HTMLTextAreaElement>(null)
  const fileRef = useRef<HTMLInputElement>(null)
  const note = visibility === 'INTERNAL'

  function insert(text: string) {
    const area = textRef.current
    const start = area?.selectionStart ?? body.length
    const end = area?.selectionEnd ?? body.length
    const next = body.slice(0, start) + text + body.slice(end)
    setBody(next)
    onTyping(next.trim().length > 0)
    requestAnimationFrame(() => {
      area?.focus()
      area?.setSelectionRange(start + text.length, start + text.length)
    })
  }

  function addFiles(event: ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(event.target.files ?? [])
    event.target.value = ''
    const tooBig = picked.filter((f) => f.size > MAX_FILE_BYTES)
    if (tooBig.length > 0) toast.error(`${tooBig.map((f) => f.name).join(', ')}: larger than 10 MB.`)
    const next = [...files, ...picked.filter((f) => f.size <= MAX_FILE_BYTES)]
    if (next.length > MAX_FILES) toast.error(`Attach at most ${MAX_FILES} files at once.`)
    setFiles(next.slice(0, MAX_FILES))
  }

  async function submit() {
    const text = body.trim()
    if (!text) {
      toast.error('Write a message first.')
      return
    }
    try {
      await send.mutateAsync({
        path: { ticket_id: ticket.id },
        body: {
          body: text,
          visibility,
          // Only people whose @name is still in the text.
          mention_ids: mentions.filter((m) => text.includes(`@${m.name}`)).map((m) => m.id),
          files,
        },
      })
      setBody('')
      setFiles([])
      setMentions([])
      onTyping(false)
      await invalidate(queryClient, 'listMessages', 'getTicket', 'listTickets')
      toast.success(note ? 'Note added.' : 'Reply sent.')
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      void submit()
    }
  }

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void submit()
      }}
      className={cn(
        'space-y-3 rounded-xl border bg-card p-3 sm:p-4',
        note && 'border-amber-300 bg-amber-50/60 dark:border-amber-500/40 dark:bg-amber-500/5',
      )}
    >
      {canNote && (
        <div role="group" aria-label="Message type" className="inline-flex rounded-lg border bg-background p-0.5">
          {(
            [
              ['PUBLIC', 'Reply to customer', PenLine],
              ['INTERNAL', 'Internal note', Lock],
            ] as const
          ).map(([value, label, Icon]) => (
            <button
              key={value}
              type="button"
              aria-pressed={visibility === value}
              onClick={() => setVisibility(value)}
              className={cn(
                'inline-flex h-9 items-center gap-1.5 rounded-md px-3 text-sm font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring',
                visibility === value ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:text-foreground',
              )}
            >
              <Icon className="size-4" aria-hidden />
              {label}
            </button>
          ))}
        </div>
      )}
      <label htmlFor="composer-body" className="sr-only">
        {note ? 'Internal note' : 'Reply'}
      </label>
      <Textarea
        id="composer-body"
        ref={textRef}
        value={body}
        onChange={(event) => {
          setBody(event.target.value)
          onTyping(event.target.value.trim().length > 0)
        }}
        onKeyDown={onKeyDown}
        rows={4}
        maxLength={20000}
        placeholder={note ? 'Only staff see this note.' : 'Write your reply...'}
        className="bg-background"
      />
      {files.length > 0 && (
        <ul className="flex flex-wrap gap-2" aria-label="Files to send">
          {files.map((file, index) => (
            <li
              key={`${file.name}-${index}`}
              className="inline-flex items-center gap-1 rounded-lg border bg-background py-1 pr-1 pl-2.5 text-xs"
            >
              <Paperclip className="size-3.5" aria-hidden />
              <span className="max-w-40 truncate">{file.name}</span>
              <span className="text-muted-foreground">{formatSize(file.size)}</span>
              <button
                type="button"
                onClick={() => setFiles(files.filter((_, i) => i !== index))}
                className="grid size-7 place-items-center rounded-md hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring"
                aria-label={`Remove ${file.name}`}
              >
                <X className="size-3.5" aria-hidden />
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <input ref={fileRef} type="file" multiple accept={FILE_ACCEPT} className="hidden" onChange={addFiles} />
        <Button type="button" variant="outline" size="sm" className="h-9" onClick={() => fileRef.current?.click()}>
          <Paperclip aria-hidden />
          Attach
        </Button>
        {staff && (
          <MentionMenu
            ticketId={ticket.id}
            onPick={(person) => {
              setMentions((current) => (current.some((m) => m.id === person.id) ? current : [...current, person]))
              insert(`@${person.name} `)
            }}
          />
        )}
        {staff && <SavedReplyMenu onPick={(text) => insert(text)} />}
        <span className="hidden text-xs text-muted-foreground sm:inline">Ctrl + Enter to send</span>
        <Button type="submit" className="ml-auto h-9" disabled={send.isPending}>
          <Send aria-hidden />
          {send.isPending ? 'Sending...' : note ? 'Add note' : 'Send reply'}
        </Button>
      </div>
    </form>
  )
}

function MentionMenu({
  ticketId,
  onPick,
}: {
  ticketId: string
  onPick: (person: { id: string; name: string }) => void
}) {
  const [open, setOpen] = useState(false)
  const people = useQuery({ ...listMentionableOptions({ path: { ticket_id: ticketId } }), enabled: open })
  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger render={<Button type="button" variant="outline" size="sm" className="h-9" />}>
        <AtSign aria-hidden />
        Mention
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="max-h-72 w-56 overflow-y-auto">
        <DropdownMenuLabel>Mention a colleague</DropdownMenuLabel>
        {people.isPending ? (
          <p className="px-2 py-1.5 text-sm text-muted-foreground">Loading...</p>
        ) : people.isError ? (
          <p className="px-2 py-1.5 text-sm text-destructive">{errorMessage(people.error)}</p>
        ) : (
          people.data.map((p) => (
            <DropdownMenuItem key={p.id} onClick={() => onPick({ id: p.id, name: p.full_name })}>
              {p.full_name}
              <span className="ml-auto text-xs text-muted-foreground">{p.role_label}</span>
            </DropdownMenuItem>
          ))
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

function SavedReplyMenu({ onPick }: { onPick: (text: string) => void }) {
  const [open, setOpen] = useState(false)
  const replies = useQuery({ ...listSavedRepliesOptions(), enabled: open })
  return (
    <DropdownMenu open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger render={<Button type="button" variant="outline" size="sm" className="h-9" />}>
        <MessageSquareText aria-hidden />
        Saved replies
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="max-h-72 w-64 overflow-y-auto">
        <DropdownMenuLabel>Insert a saved reply</DropdownMenuLabel>
        {replies.isPending ? (
          <p className="px-2 py-1.5 text-sm text-muted-foreground">Loading...</p>
        ) : replies.isError ? (
          <p className="px-2 py-1.5 text-sm text-destructive">{errorMessage(replies.error)}</p>
        ) : replies.data.length === 0 ? (
          <p className="px-2 py-1.5 text-sm text-muted-foreground">
            None yet. Add them in Settings, Saved replies.
          </p>
        ) : (
          replies.data.map((r) => (
            <DropdownMenuItem key={r.id} onClick={() => onPick(r.body)}>
              <span className="truncate">{r.title}</span>
            </DropdownMenuItem>
          ))
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

/**
 * Sends a heartbeat every 10 seconds while the page is open, and warns when
 * another staff member is viewing or replying to the same ticket.
 */
function PresenceBanner({ ticketId, replying }: { ticketId: string; replying: boolean }) {
  const state = replying ? 'replying' : 'viewing'
  const others = useQuery({
    queryKey: ['presence', ticketId, state],
    queryFn: async () => (await heartbeat({ path: { ticket_id: ticketId }, body: { state } })).data,
    refetchInterval: 10_000,
    refetchIntervalInBackground: false,
    staleTime: 0,
  })

  useEffect(() => {
    return () => {
      void leaveTicket({ path: { ticket_id: ticketId } }).catch(() => {})
    }
  }, [ticketId])

  const people = others.data ?? []
  if (people.length === 0) return null
  const writing = people.filter((p) => p.state === 'replying')
  const names = (list: typeof people) => list.map((p) => p.user.full_name).join(', ')
  return (
    <p
      role="status"
      className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-950 dark:border-amber-500/40 dark:bg-amber-500/10 dark:text-amber-100"
    >
      <Eye className="mt-0.5 size-4 shrink-0" aria-hidden />
      {writing.length > 0
        ? `${names(writing)} ${writing.length === 1 ? 'is' : 'are'} replying to this ticket right now.`
        : `${names(people)} ${people.length === 1 ? 'is' : 'are'} also viewing this ticket.`}
    </p>
  )
}
