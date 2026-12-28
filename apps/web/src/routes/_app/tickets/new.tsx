import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { FormField, SelectField, TextareaField } from '@/components/form-field'
import { FilePicker } from '@/components/file-picker'
import { EmptyState, ErrorState, PageHeader } from '@/components/page'
import { TagsField } from '@/components/tag-input'
import { Button, buttonVariants } from '@/components/ui/button'
import { FieldGroup } from '@/components/ui/field'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api/client'
import type { ProjectOption, TicketPriority, TicketType } from '@/lib/api/gen'
import {
  addMessageMutation,
  createTicketMutation,
  listRaiseProjectsOptions,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { showFormError } from '@/lib/forms'
import { guardRight } from '@/lib/guards'
import { PRIORITIES, PRIORITY_LABEL, TYPE_LABEL } from '@/lib/tickets'
import { ticketDescriptionField, ticketTitleField } from '@/lib/validation'

export const Route = createFileRoute('/_app/tickets/new')({
  beforeLoad: guardRight('tickets', 'create'),
  component: NewTicketPage,
})

const schema = z.object({
  project_id: z.string().min(1, 'Choose a project.'),
  title: ticketTitleField,
  description: ticketDescriptionField,
  type: z.string().min(1, 'Choose a type.'),
  priority: z.string(),
  tags: z.array(z.string()),
})
type Values = z.infer<typeof schema>

const PRIORITY_ITEMS = Object.fromEntries(PRIORITIES.map((p) => [p, PRIORITY_LABEL[p]]))

function NewTicketPage() {
  const { user } = Route.useRouteContext()
  const projects = useQuery(listRaiseProjectsOptions())
  const customer = user.role === 'CUSTOMER'

  return (
    <>
      <Link
        to="/tickets"
        className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />
        Tickets
      </Link>
      <PageHeader
        title="New ticket"
        description={
          customer
            ? 'Tell us what went wrong or what you need. The support team replies on the ticket.'
            : 'Raise a ticket for a customer project.'
        }
      />
      {projects.isPending ? (
        <div className="max-w-2xl space-y-4 rounded-xl border bg-card p-6" aria-busy="true" aria-label="Loading">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      ) : projects.isError ? (
        <ErrorState message={errorMessage(projects.error)} onRetry={() => void projects.refetch()} />
      ) : projects.data.length === 0 ? (
        <EmptyState
          title="No project to raise a ticket in"
          description={
            customer
              ? 'Your company has no active project yet. Ask your contact at the support team.'
              : 'There is no active project you work on. Ask an admin to add you to a project team.'
          }
        />
      ) : (
        <NewTicketForm projects={projects.data} />
      )}
    </>
  )
}

function NewTicketForm({ projects }: { projects: ProjectOption[] }) {
  const { user } = Route.useRouteContext()
  const staff = user.role !== 'CUSTOMER'
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const create = useMutation(createTicketMutation())
  const upload = useMutation(addMessageMutation())
  const [files, setFiles] = useState<File[]>([])
  const busy = create.isPending || upload.isPending
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      project_id: projects.length === 1 ? (projects[0]?.id ?? '') : '',
      title: '',
      description: '',
      type: '',
      priority: 'MEDIUM',
      tags: [],
    },
  })
  const projectItems = Object.fromEntries(
    projects.map((p) => [p.id, staff ? `${p.customer_name} / ${p.name}` : p.name]),
  )

  const submit = form.handleSubmit(async (values) => {
    try {
      const ticket = await create.mutateAsync({
        body: {
          project_id: values.project_id,
          title: values.title,
          description: values.description,
          type: values.type as TicketType,
          ...(staff ? { priority: values.priority as TicketPriority, tags: values.tags } : {}),
        },
      })
      if (files.length > 0) {
        // The files go in as the first reply, so they sit in the conversation
        // with every later file (and follow the same visibility rules).
        try {
          await upload.mutateAsync({
            path: { ticket_id: ticket.id },
            body: { body: 'Files added when the ticket was raised.', visibility: 'PUBLIC', files },
          })
        } catch (error) {
          toast.error(`${ticket.number} was created, but the files were not added: ${errorMessage(error)}`)
        }
      }
      await invalidate(queryClient, 'listTickets')
      toast.success(`${ticket.number} created.`)
      await navigate({ to: '/tickets/$ticketId', params: { ticketId: ticket.id } })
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
      className="max-w-2xl space-y-6 rounded-xl border bg-card p-4 sm:p-6"
    >
      <FieldGroup>
        <SelectField
          control={form.control}
          name="project_id"
          label="Project"
          items={projectItems}
          placeholder="Choose a project"
        />
        <FormField
          control={form.control}
          name="title"
          label="Title"
          placeholder="Short summary, for example: Payment page shows an error"
          maxLength={200}
        />
        <TextareaField
          control={form.control}
          name="description"
          label="Description"
          rows={7}
          description="What happened, what you expected, and the steps to see it again."
        />
        <FilePicker files={files} onChange={setFiles} disabled={busy} />
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            control={form.control}
            name="type"
            label="Type"
            items={TYPE_LABEL}
            placeholder="Choose a type"
          />
          {staff && (
            <SelectField
              control={form.control}
              name="priority"
              label="Priority"
              items={PRIORITY_ITEMS}
              description="Sets the due date."
            />
          )}
        </div>
        {staff && <TagsField control={form.control} name="tags" />}
      </FieldGroup>
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Link to="/tickets" className={buttonVariants({ variant: 'outline' })}>
          Cancel
        </Link>
        <Button type="submit" disabled={busy}>
          {busy ? 'Creating...' : 'Create ticket'}
        </Button>
      </div>
    </form>
  )
}
