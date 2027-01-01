import { t, translateName } from '@/lib/i18n'
import { zodResolver } from '@hookform/resolvers/zod'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { useDeferredValue, useState } from 'react'
import { FormProvider, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { StatusBadge } from '@/components/badges'
import { FormDialog } from '@/components/form-dialog'
import { FormField, SelectField, TextareaField } from '@/components/form-field'
import { RadioCard } from '@/components/radio-card'
import { TagsField } from '@/components/tag-input'
import { ClassificationFields } from '@/components/ticket-classification'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Field, FieldDescription, FieldGroup, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api/client'
import type { TicketDetail, TicketOptions, TicketPriority, TicketRef } from '@/lib/api/gen'
import {
  assignTicketMutation,
  getOrganisationOptionsOptions,
  getTicketOptionsOptions,
  listAssignableOptions,
  listMergeCandidatesOptions,
  mergeTicketMutation,
  overridePriorityMutation,
  updateTicketMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { showFormError } from '@/lib/forms'
import { idOrNull, NONE, optionItems } from '@/lib/organisation'
import { classificationBody, classificationShape, classificationValues } from '@/lib/ticket-classification'
import { PRIORITY_ITEMS } from '@/lib/tickets'
import { ticketDescriptionField, ticketTitleField } from '@/lib/validation'

type DialogProps = {
  ticket: TicketDetail
  open: boolean
  onOpenChange: (open: boolean) => void
}

/** Lists and the page that show this ticket load it again after a change. */
const TICKET_QUERIES = ['getTicket', 'getHistory', 'listTickets'] as const

// Each dialog's form lives in its own component inside DialogContent. The
// content is removed when the dialog closes, so every opening starts from
// the ticket as saved, and a reload of the ticket never wipes what is typed.

const editSchema = z.object({
  title: ticketTitleField,
  description: ticketDescriptionField,
  ...classificationShape,
  department_id: z.string(),
  location_id: z.string(),
  tags: z.array(z.string()),
})
type EditValues = z.infer<typeof editSchema>

export function EditTicketDialog({ ticket, open, onOpenChange }: DialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{t('Edit {{number}}', { number: ticket.number })}</DialogTitle>
          <DialogDescription>{t('Every change is kept in the ticket history.')}</DialogDescription>
        </DialogHeader>
        <EditBody ticket={ticket} onDone={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  )
}

/** The form needs the choices first, or a saved one would look empty. */
function EditBody({ ticket, onDone }: { ticket: TicketDetail; onDone: () => void }) {
  const options = useQuery(getTicketOptionsOptions())
  if (options.isPending) {
    return (
      <div className="space-y-3" aria-busy="true" aria-label={t('Loading')}>
        <Skeleton className="h-9 w-full" />
        <Skeleton className="h-32 w-full" />
      </div>
    )
  }
  if (options.isError) {
    return (
      <p role="alert" className="text-sm text-destructive">
        {errorMessage(options.error)}
      </p>
    )
  }
  return <EditForm ticket={ticket} options={options.data} onDone={onDone} />
}

function EditForm({
  ticket,
  options,
  onDone,
}: {
  ticket: TicketDetail
  options: TicketOptions
  onDone: () => void
}) {
  const queryClient = useQueryClient()
  const update = useMutation(updateTicketMutation())
  const organisation = useQuery(getOrganisationOptionsOptions())
  const form = useForm<EditValues>({
    resolver: zodResolver(editSchema),
    defaultValues: {
      title: ticket.title,
      description: ticket.description,
      ...classificationValues(ticket),
      tags: ticket.tags,
      department_id: ticket.department?.id ?? NONE,
      location_id: ticket.location?.id ?? NONE,
    },
  })

  const submit = form.handleSubmit(async (values) => {
    try {
      await update.mutateAsync({
        path: { ticket_id: ticket.id },
        body: {
          title: values.title,
          description: values.description,
          ...classificationBody(values, true),
          tags: values.tags,
          department_id: idOrNull(values.department_id),
          location_id: idOrNull(values.location_id),
        },
      })
      await invalidate(queryClient, ...TICKET_QUERIES)
      toast.success(t('Ticket saved.'))
      onDone()
    } catch (error) {
      showFormError(form, error)
    }
  })

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void submit()
      }}
      className="grid gap-4"
    >
      <FieldGroup>
        <FormField control={form.control} name="title" label={t('Title')} maxLength={200} />
        <TextareaField control={form.control} name="description" label={t('Description')} rows={6} />
        <FormProvider {...form}>
          <ClassificationFields options={options} staff ticket={ticket} />
        </FormProvider>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            control={form.control}
            name="department_id"
            label={t('Department')}
            items={optionItems(organisation.data?.departments, t('Not set'), ticket.department)}
          />
          <SelectField
            control={form.control}
            name="location_id"
            label={t('Location')}
            items={optionItems(organisation.data?.locations, t('Not set'), ticket.location)}
          />
        </div>
        <TagsField control={form.control} name="tags" />
      </FieldGroup>
      <DialogFooter>
        <DialogClose render={<Button type="button" variant="outline" disabled={update.isPending} />}>{t('Cancel')}</DialogClose>
        <Button type="submit" disabled={update.isPending}>
          {update.isPending ? t('Saving...') : t('Save')}
        </Button>
      </DialogFooter>
    </form>
  )
}

const overrideSchema = z.object({
  priority: z.string(),
  reason: z
    .string()
    .trim()
    .min(1, t('Say why the priority is different.'))
    .max(500, t('{{label}} must be at most {{max}} characters.', { label: t('Reason'), max: 500 })),
})

/** Sets a priority by hand, with a reason. Mounted only while open. */
export function PriorityDialog({ ticket, onClose }: { ticket: TicketDetail; onClose: () => void }) {
  const queryClient = useQueryClient()
  const override = useMutation(overridePriorityMutation())
  const form = useForm({
    resolver: zodResolver(overrideSchema),
    defaultValues: { priority: ticket.priority as string, reason: ticket.triage?.reason ?? '' },
  })

  const submit = form.handleSubmit(async ({ priority, reason }) => {
    try {
      await override.mutateAsync({
        path: { ticket_id: ticket.id },
        body: { priority: priority as TicketPriority, reason },
      })
      await invalidate(queryClient, ...TICKET_QUERIES)
      toast.success(t('Priority saved.'))
      onClose()
    } catch (error) {
      showFormError(form, error)
    }
  })

  return (
    <FormDialog
      open
      onOpenChange={(open) => !open && onClose()}
      title={t('Set the priority by hand')}
      description={t('It stays when impact or urgency change, and it moves the due date. The reason is kept in the history.')}
      submitLabel={t('Save')}
      pending={override.isPending}
      onSubmit={() => void submit()}
    >
      <SelectField control={form.control} name="priority" label={t('Priority')} items={PRIORITY_ITEMS} />
      <TextareaField control={form.control} name="reason" label={t('Reason')} rows={3} />
    </FormDialog>
  )
}

export function AssignDialog({ ticket, open, onOpenChange }: DialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{t('Team, owner and helpers')}</DialogTitle>
          <DialogDescription>
            {t('The owner is responsible for {{number}}. Helpers work on it too.', { number: ticket.number })}
          </DialogDescription>
        </DialogHeader>
        <AssignForm ticket={ticket} onDone={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  )
}

function AssignForm({ ticket, onDone }: { ticket: TicketDetail; onDone: () => void }) {
  const queryClient = useQueryClient()
  const [team, setTeam] = useState(ticket.team?.id ?? NONE)
  const organisation = useQuery(getOrganisationOptionsOptions())
  const staff = useQuery({
    ...listAssignableOptions({ path: { ticket_id: ticket.id }, query: { team_id: idOrNull(team) } }),
    placeholderData: keepPreviousData,
  })
  const assign = useMutation(assignTicketMutation())
  const [owner, setOwner] = useState(ticket.owner?.id ?? '')
  const [helpers, setHelpers] = useState(() => ticket.helpers.map((h) => h.id))
  const [error, setError] = useState<string | null>(null)

  async function save() {
    setError(null)
    try {
      await assign.mutateAsync({
        path: { ticket_id: ticket.id },
        body: {
          team_id: idOrNull(team),
          owner_id: owner || null,
          helper_ids: helpers.filter((id) => id !== owner),
        },
      })
      await invalidate(queryClient, ...TICKET_QUERIES)
      toast.success(t('Saved.'))
      onDone()
    } catch (err) {
      setError(errorMessage(err))
    }
  }

  if (staff.isPending) {
    return (
      <div className="space-y-3" aria-busy="true" aria-label={t('Loading')}>
        <Skeleton className="h-9 w-full" />
        <Skeleton className="h-24 w-full" />
      </div>
    )
  }
  if (staff.isError) {
    return (
      <p role="alert" className="text-sm text-destructive">
        {errorMessage(staff.error)}
      </p>
    )
  }

  const people = staff.data
  const items = Object.fromEntries(people.map((p) => [p.id, p.full_name]))
  const others = people.filter((p) => p.id !== owner)
  const teamItems = optionItems(organisation.data?.teams, t('No team'), ticket.team)

  /** People belong to teams, so a new team starts with nobody chosen. */
  function moveTo(next: string) {
    const back = next === (ticket.team?.id ?? NONE)
    setTeam(next)
    setOwner(back ? (ticket.owner?.id ?? '') : '')
    setHelpers(back ? ticket.helpers.map((h) => h.id) : [])
  }

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void save()
      }}
      className="grid gap-4"
    >
      <Field>
        <FieldLabel htmlFor="assign-team">{t('Team')}</FieldLabel>
        <Select items={teamItems} value={team} onValueChange={(value) => moveTo(value ?? NONE)}>
          <SelectTrigger id="assign-team" className="w-full">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {Object.entries(teamItems).map(([id, name]) => (
              <SelectItem key={id} value={id}>
                {name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </Field>
      {people.length === 0 ? (
        <p className="rounded-lg border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">{t('Nobody is on this team yet. Add staff to the team first.')}</p>
      ) : (
        <>
          <Field>
            <FieldLabel htmlFor="assign-owner">{t('Owner')}</FieldLabel>
            <Select items={items} value={owner || null} onValueChange={(value) => setOwner(value ?? '')}>
              <SelectTrigger id="assign-owner" className="w-full">
                <SelectValue placeholder={t('Choose the owner')} />
              </SelectTrigger>
              <SelectContent>
                {people.map((p) => (
                  <SelectItem key={p.id} value={p.id}>
                    {p.full_name}
                    <span className="text-xs text-muted-foreground">{translateName(p.role_label)}</span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <FieldDescription>{t('Only staff who can work for the chosen team are listed.')}</FieldDescription>
          </Field>
          <fieldset className="grid gap-1">
            <legend className="mb-1 text-sm font-medium">{t('Helpers (optional)')}</legend>
            {others.length === 0 ? (
              <p className="text-sm text-muted-foreground">{t('Nobody else is on this team.')}</p>
            ) : (
              others.map((p) => (
                <label
                  key={p.id}
                  className="flex min-h-10 cursor-pointer items-center gap-3 rounded-md px-1 text-sm hover:bg-muted/50"
                >
                  <Checkbox
                    checked={helpers.includes(p.id)}
                    onCheckedChange={(checked) =>
                      setHelpers((current) =>
                        checked ? [...current, p.id] : current.filter((id) => id !== p.id),
                      )
                    }
                  />
                  <span className="flex-1">{p.full_name}</span>
                  <span className="text-xs text-muted-foreground">{translateName(p.role_label)}</span>
                </label>
              ))
            )}
          </fieldset>
        </>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <DialogFooter>
        <DialogClose render={<Button type="button" variant="outline" disabled={assign.isPending} />}>{t('Cancel')}</DialogClose>
        <Button type="submit" disabled={assign.isPending || staff.isPlaceholderData}>
          {assign.isPending ? t('Saving...') : t('Save')}
        </Button>
      </DialogFooter>
    </form>
  )
}

export function MergeDialog({ ticket, open, onOpenChange }: DialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-lg">
        <MergeForm ticket={ticket} onDone={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  )
}

function MergeForm({ ticket, onDone }: { ticket: TicketDetail; onDone: () => void }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const typed = useDeferredValue(search.trim())
  const candidates = useQuery({
    ...listMergeCandidatesOptions({
      path: { ticket_id: ticket.id },
      query: typed ? { search: typed } : undefined,
    }),
    placeholderData: keepPreviousData,
  })
  const merge = useMutation(mergeTicketMutation())
  const [target, setTarget] = useState<TicketRef | null>(null)
  const [confirming, setConfirming] = useState(false)

  async function run(into: TicketRef) {
    try {
      const result = await merge.mutateAsync({
        path: { ticket_id: ticket.id },
        body: { target_id: into.id },
      })
      await invalidate(queryClient, ...TICKET_QUERIES, 'listMergeCandidates')
      toast.success(t('{{from}} merged into {{into}}.', { from: ticket.number, into: result.number }))
      onDone()
      await navigate({ to: '/tickets/$ticketId', params: { ticketId: result.id } })
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  if (confirming && target) {
    return (
      <>
        <DialogHeader>
          <DialogTitle>
            {t('Merge {{from}} into {{into}}?', { from: ticket.number, into: target.number })}
          </DialogTitle>
          <DialogDescription>
            {t('{{from}} will be closed. Its messages and files move to {{into}}, and both histories show the merge. This cannot be undone.', { from: ticket.number, into: target.number })}
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" disabled={merge.isPending} onClick={() => setConfirming(false)}>{t('Back')}</Button>
          <Button variant="destructive" disabled={merge.isPending} onClick={() => void run(target)}>
            {merge.isPending ? t('Merging...') : t('Merge')}
          </Button>
        </DialogFooter>
      </>
    )
  }

  return (
    <>
      <DialogHeader>
        <DialogTitle>{t('Merge {{number}}', { number: ticket.number })}</DialogTitle>
        <DialogDescription>{t('Choose the open ticket from the same requester that this one repeats.')}</DialogDescription>
      </DialogHeader>
      <div className="grid gap-3">
        <Field>
          <FieldLabel htmlFor="merge-search">{t('Find a ticket')}</FieldLabel>
          <Input
            id="merge-search"
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t('Number or words from the title')}
            autoComplete="off"
          />
        </Field>
        {candidates.isPending ? (
          <Skeleton className="h-28 w-full" />
        ) : candidates.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(candidates.error)}
          </p>
        ) : candidates.data.length === 0 ? (
          <p className="rounded-lg border border-dashed px-4 py-6 text-center text-sm text-muted-foreground">{t('No open ticket from this requester matches.')}</p>
        ) : (
          <div role="radiogroup" aria-label={t('Ticket to merge into')} className="grid max-h-72 gap-1.5 overflow-y-auto p-0.5">
            {candidates.data.map((c) => (
              <RadioCard
                key={c.id}
                name="merge-target"
                value={c.id}
                checked={target?.id === c.id}
                onSelect={() => setTarget(c)}
              >
                <span className="min-w-0 flex-1">
                  <span className="block text-xs text-muted-foreground tabular-nums">{c.number}</span>
                  <span className="block truncate font-medium">{c.title}</span>
                </span>
                <StatusBadge status={c.status} />
              </RadioCard>
            ))}
          </div>
        )}
      </div>
      <DialogFooter>
        <DialogClose render={<Button type="button" variant="outline" />}>{t('Cancel')}</DialogClose>
        <Button disabled={!target} onClick={() => setConfirming(true)}>{t('Continue')}</Button>
      </DialogFooter>
    </>
  )
}
