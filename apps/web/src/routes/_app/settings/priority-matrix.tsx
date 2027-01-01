import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { Controller, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { PriorityBadge } from '@/components/badges'
import { ErrorState, PageHeader } from '@/components/page'
import { Button } from '@/components/ui/button'
import { FieldLabel } from '@/components/ui/field'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api/client'
import type { Level, PriorityMatrix, TicketPriority } from '@/lib/api/gen'
import { getPriorityMatrixOptions, updatePriorityMatrixMutation } from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { can } from '@/lib/auth'
import { showFormError } from '@/lib/forms'
import { guardPage } from '@/lib/guards'
import { t } from '@/lib/i18n'
import { LEVEL_LABEL, LEVELS, PRIORITIES, PRIORITY_ITEMS } from '@/lib/tickets'

export const Route = createFileRoute('/_app/settings/priority-matrix')({
  beforeLoad: guardPage('/settings/priority-matrix'),
  component: PriorityMatrixPage,
})

const priority = z.enum(['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'])
const row = z.object({ HIGH: priority, MEDIUM: priority, LOW: priority })
/** Impact, then urgency: values.HIGH.LOW is high impact with low urgency. */
const schema = z.object({ HIGH: row, MEDIUM: row, LOW: row })
type Values = z.infer<typeof schema>

/** The API always sends all nine cells. */
function toValues({ cells }: PriorityMatrix): Values {
  const cell = (impact: Level, urgency: Level): TicketPriority =>
    cells.find((c) => c.impact === impact && c.urgency === urgency)?.priority ?? 'MEDIUM'
  const line = (impact: Level) => ({
    HIGH: cell(impact, 'HIGH'),
    MEDIUM: cell(impact, 'MEDIUM'),
    LOW: cell(impact, 'LOW'),
  })
  return { HIGH: line('HIGH'), MEDIUM: line('MEDIUM'), LOW: line('LOW') }
}

function fromValues(values: Values): PriorityMatrix {
  return {
    cells: LEVELS.flatMap((impact) =>
      LEVELS.map((urgency) => ({ impact, urgency, priority: values[impact][urgency] })),
    ),
  }
}

function PriorityMatrixPage() {
  const matrix = useQuery(getPriorityMatrixOptions())
  return (
    <>
      <PageHeader
        title={t('Priority matrix')}
        description={t('Impact is how many people are affected. Urgency is how soon they need it. Together they set the priority.')}
      />
      {matrix.isPending ? (
        <div className="max-w-3xl space-y-4" aria-busy="true" aria-label={t('Loading')}>
          {LEVELS.map((level) => (
            <Skeleton key={level} className="h-28 w-full rounded-xl" />
          ))}
        </div>
      ) : matrix.isError ? (
        <ErrorState message={errorMessage(matrix.error)} onRetry={() => void matrix.refetch()} />
      ) : (
        <MatrixForm matrix={matrix.data} />
      )}
    </>
  )
}

function MatrixForm({ matrix }: { matrix: PriorityMatrix }) {
  const { user } = Route.useRouteContext()
  const readOnly = !can(user, 'settings', 'update')
  const queryClient = useQueryClient()
  const save = useMutation(updatePriorityMatrixMutation())
  const form = useForm<Values>({ resolver: zodResolver(schema), defaultValues: toValues(matrix) })

  const submit = form.handleSubmit(async (values) => {
    try {
      form.reset(toValues(await save.mutateAsync({ body: fromValues(values) })))
      await invalidate(queryClient, 'getPriorityMatrix', 'getTicket')
      toast.success(t('Priority matrix saved. Existing tickets keep their priority.'))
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
      className="max-w-3xl space-y-4"
    >
      {readOnly && (
        <p role="status" className="rounded-lg border bg-muted/40 px-4 py-3 text-sm text-muted-foreground">
          {t('You can see these rules. Only people with the right to edit settings can change them.')}
        </p>
      )}
      <div className="divide-y rounded-xl border bg-card">
        {LEVELS.map((impact) => (
          <fieldset key={impact} className="p-4 sm:px-6">
            <legend className="float-start mb-3 w-full font-medium">
              {t('Impact: {{level}}', { level: LEVEL_LABEL[impact] })}
            </legend>
            <div className="clear-both grid gap-3 sm:grid-cols-3 sm:gap-4">
              {LEVELS.map((urgency) => (
                <Controller
                  key={urgency}
                  control={form.control}
                  name={`${impact}.${urgency}`}
                  render={({ field }) => {
                    const id = `cell-${impact}-${urgency}`
                    return (
                      <div className="grid grid-cols-2 items-center gap-2 sm:grid-cols-1">
                        <FieldLabel htmlFor={id} className="font-normal text-muted-foreground">
                          {t('Urgency: {{level}}', { level: LEVEL_LABEL[urgency] })}
                        </FieldLabel>
                        <Select
                          items={PRIORITY_ITEMS}
                          value={field.value}
                          onValueChange={(value) => value && field.onChange(value)}
                          disabled={readOnly}
                        >
                          <SelectTrigger id={id} ref={field.ref} onBlur={field.onBlur} className="w-full">
                            <SelectValue>{(value: TicketPriority) => <PriorityBadge priority={value} />}</SelectValue>
                          </SelectTrigger>
                          <SelectContent>
                            {PRIORITIES.map((p) => (
                              <SelectItem key={p} value={p}>
                                <PriorityBadge priority={p} />
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </div>
                    )
                  }}
                />
              ))}
            </div>
          </fieldset>
        ))}
      </div>
      <p className="text-sm text-muted-foreground">
        {t('A change is used for new tickets and for later edits of impact or urgency.')}
      </p>
      {!readOnly && (
        <div className="flex justify-end">
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? t('Saving...') : t('Save matrix')}
          </Button>
        </div>
      )}
    </form>
  )
}
