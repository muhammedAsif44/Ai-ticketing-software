import { t } from '@/lib/i18n'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'
import { FormProvider, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { FormField, SelectField, TextareaField } from '@/components/form-field'
import { FilePicker } from '@/components/file-picker'
import { ErrorState, PageHeader } from '@/components/page'
import { TagsField } from '@/components/tag-input'
import { ClassificationFields } from '@/components/ticket-classification'
import { Button, buttonVariants } from '@/components/ui/button'
import { FieldGroup } from '@/components/ui/field'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api/client'
import type { OrganisationOptions, StaffOption, TicketOptions } from '@/lib/api/gen'
import {
  addMessageMutation,
  createTicketMutation,
  getOrganisationOptionsOptions,
  getTicketOptionsOptions,
  listRequestersOptions,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { showFormError } from '@/lib/forms'
import { guardRight } from '@/lib/guards'
import { idOrNull, NONE, optionItems } from '@/lib/organisation'
import { classificationBody, classificationShape, classificationValues } from '@/lib/ticket-classification'
import { ticketDescriptionField, ticketTitleField } from '@/lib/validation'

export const Route = createFileRoute('/_app/tickets/new')({
  beforeLoad: guardRight('tickets', 'create'),
  component: NewTicketPage,
})

const schema = z.object({
  requester_id: z.string(),
  department_id: z.string(),
  location_id: z.string(),
  title: ticketTitleField,
  description: ticketDescriptionField,
  ...classificationShape,
  tags: z.array(z.string()),
})
type Values = z.infer<typeof schema>

function NewTicketPage() {
  const { user } = Route.useRouteContext()
  const staff = user.role !== 'CUSTOMER'
  const options = useQuery(getOrganisationOptionsOptions())
  const requesters = useQuery({ ...listRequestersOptions(), enabled: staff })
  const choices = useQuery(getTicketOptionsOptions())
  const failed = options.error ?? choices.error ?? requesters.error

  return (
    <>
      <Link
        to="/tickets"
        className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />{t('Tickets')}</Link>
      <PageHeader
        title={t('New ticket')}
        description={
          staff
            ? t('Raise a ticket for yourself or for another person.')
            : t('Tell us what went wrong or what you need. The support team replies on the ticket.')
        }
      />
      {failed ? (
        <ErrorState
          message={errorMessage(failed)}
          onRetry={() => void Promise.all([options.refetch(), choices.refetch(), staff && requesters.refetch()])}
        />
      ) : !options.data || !choices.data || (staff && !requesters.data) ? (
        <div className="max-w-2xl space-y-4 rounded-xl border bg-card p-6" aria-busy="true" aria-label={t('Loading')}>
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      ) : (
        <NewTicketForm options={options.data} choices={choices.data} requesters={requesters.data ?? []} />
      )}
    </>
  )
}

function NewTicketForm({
  options,
  choices,
  requesters,
}: {
  options: OrganisationOptions
  choices: TicketOptions
  requesters: StaffOption[]
}) {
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
      requester_id: NONE,
      department_id: NONE,
      location_id: NONE,
      title: '',
      description: '',
      ...classificationValues(),
      // Requesters have to choose one, once there are any.
      category_id: staff || choices.categories.length === 0 ? NONE : '',
      tags: [],
    },
  })
  const requesterItems = {
    [NONE]: t('Myself'),
    ...Object.fromEntries(requesters.filter((p) => p.id !== user.id).map((p) => [p.id, p.full_name])),
  }
  const departmentItems = optionItems(options.departments, t("From the requester's profile"))
  const locationItems = optionItems(options.locations, t("From the requester's profile"))

  const submit = form.handleSubmit(async (values) => {
    try {
      const ticket = await create.mutateAsync({
        body: {
          requester_id: idOrNull(values.requester_id),
          department_id: idOrNull(values.department_id),
          location_id: idOrNull(values.location_id),
          title: values.title,
          description: values.description,
          ...classificationBody(values, staff),
          ...(staff ? { tags: values.tags } : {}),
        },
      })
      if (files.length > 0) {
        // The files go in as the first reply, so they sit in the conversation
        // with every later file (and follow the same visibility rules).
        try {
          await upload.mutateAsync({
            path: { ticket_id: ticket.id },
            body: { body: t('Files added when the ticket was raised.'), visibility: 'PUBLIC', files },
          })
        } catch (error) {
          toast.error(t('{{number}} was created, but the files were not added: {{error}}', { number: ticket.number, error: errorMessage(error) }))
        }
      }
      await invalidate(queryClient, 'listTickets')
      toast.success(t('{{number}} created.', { number: ticket.number }))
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
        {staff && (
          <SelectField control={form.control} name="requester_id" label={t('Requester')} items={requesterItems} />
        )}
        <FormField
          control={form.control}
          name="title"
          label={t('Title')}
          placeholder={t('Short summary, for example: Payment page shows an error')}
          maxLength={200}
        />
        <TextareaField
          control={form.control}
          name="description"
          label={t('Description')}
          rows={7}
          description={t('What happened, what you expected, and the steps to see it again.')}
        />
        <FilePicker files={files} onChange={setFiles} disabled={busy} />
        <FormProvider {...form}>
          <ClassificationFields options={choices} staff={staff} />
        </FormProvider>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField control={form.control} name="department_id" label={t('Department')} items={departmentItems} />
          <SelectField control={form.control} name="location_id" label={t('Location')} items={locationItems} />
        </div>
        {staff && <TagsField control={form.control} name="tags" />}
      </FieldGroup>
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Link to="/tickets" className={buttonVariants({ variant: 'outline' })}>{t('Cancel')}</Link>
        <Button type="submit" disabled={busy}>
          {busy ? t('Creating...') : t('Create ticket')}
        </Button>
      </div>
    </form>
  )
}
