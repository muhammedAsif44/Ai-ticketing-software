import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { FormDialog } from '@/components/form-dialog'
import { FormField, SelectField, TextareaField } from '@/components/form-field'
import type { ProjectDetail } from '@/lib/api/gen'
import {
  createProjectMutation,
  listCustomersOptions,
  updateProjectMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { showFormError } from '@/lib/forms'
import { nameField, optionalText, orNull } from '@/lib/validation'

const projectSchema = z.object({
  customer_id: z.string().min(1, 'Choose a customer.'),
  name: nameField,
  description: optionalText(2000, 'Description'),
})
type ProjectValues = z.infer<typeof projectSchema>

/** New project. With customerId the customer is fixed (opened from its page). */
export function NewProjectDialog({
  open,
  onOpenChange,
  customerId,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  customerId?: string
}) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  // Active customers to choose from. 100 is the API's page limit.
  const customers = useQuery({
    ...listCustomersOptions({ query: { status: 'active', page_size: 100 } }),
    enabled: open && !customerId,
  })
  const form = useForm<ProjectValues>({
    resolver: zodResolver(projectSchema),
    defaultValues: { customer_id: customerId ?? '', name: '', description: '' },
  })
  const create = useMutation(createProjectMutation())

  const submit = form.handleSubmit(async (values) => {
    try {
      const project = await create.mutateAsync({
        body: { ...values, description: orNull(values.description) },
      })
      await invalidate(queryClient, 'listProjects', 'listCustomers', 'getCustomer')
      toast.success(`${project.name} added.`)
      onOpenChange(false)
      form.reset()
      await navigate({ to: '/projects/$projectId', params: { projectId: project.id } })
    } catch (error) {
      showFormError(form, error, 'name')
    }
  })

  const customerItems = Object.fromEntries(
    (customers.data?.items ?? []).map((c) => [c.id, c.name]),
  )

  return (
    <FormDialog
      open={open}
      onOpenChange={(next) => {
        onOpenChange(next)
        if (!next) form.reset()
      }}
      title="New project"
      description="Then add Support staff to its team so they can work on its tickets."
      submitLabel="Add project"
      pending={create.isPending}
      onSubmit={() => void submit()}
    >
      {!customerId && (
        <SelectField
          control={form.control}
          name="customer_id"
          label="Customer"
          items={customerItems}
          placeholder={customers.isPending ? 'Loading customers...' : 'Choose a customer'}
          disabled={customers.isPending}
        />
      )}
      <FormField control={form.control} name="name" label="Project name" />
      <TextareaField
        control={form.control}
        name="description"
        label="Description (optional)"
        rows={3}
      />
    </FormDialog>
  )
}

const editSchema = projectSchema.omit({ customer_id: true })
type EditValues = z.infer<typeof editSchema>

export function EditProjectDialog({
  project,
  open,
  onOpenChange,
}: {
  project: ProjectDetail
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const queryClient = useQueryClient()
  const form = useForm<EditValues>({
    resolver: zodResolver(editSchema),
    defaultValues: { name: project.name, description: project.description ?? '' },
  })
  const update = useMutation(updateProjectMutation())

  // Start from the saved values each time the dialog opens.
  useEffect(() => {
    if (open) form.reset({ name: project.name, description: project.description ?? '' })
  }, [open, project, form])

  const submit = form.handleSubmit(async (values) => {
    try {
      await update.mutateAsync({
        path: { project_id: project.id },
        body: { name: values.name, description: orNull(values.description) },
      })
      await invalidate(queryClient, 'getProject', 'listProjects')
      toast.success('Project saved.')
      onOpenChange(false)
    } catch (error) {
      showFormError(form, error, 'name')
    }
  })

  return (
    <FormDialog
      open={open}
      onOpenChange={onOpenChange}
      title="Edit project"
      submitLabel="Save"
      pending={update.isPending}
      onSubmit={() => void submit()}
    >
      <FormField control={form.control} name="name" label="Project name" />
      <TextareaField
        control={form.control}
        name="description"
        label="Description (optional)"
        rows={3}
      />
    </FormDialog>
  )
}
