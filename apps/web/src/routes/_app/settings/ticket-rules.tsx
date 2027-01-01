import { t } from '@/lib/i18n'
import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { Controller, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { FormField } from '@/components/form-field'
import { ErrorState, PageHeader } from '@/components/page'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { FieldError } from '@/components/ui/field'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api/client'
import type { TicketPriority, TicketRules } from '@/lib/api/gen'
import { getTicketRulesOptions, updateTicketRulesMutation } from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { can } from '@/lib/auth'
import { showFormError } from '@/lib/forms'
import { guardPage } from '@/lib/guards'
import { PRIORITIES, PRIORITY_LABEL } from '@/lib/tickets'

export const Route = createFileRoute('/_app/settings/ticket-rules')({
  beforeLoad: guardPage('/settings/ticket-rules'),
  component: TicketRulesPage,
})

const DAYS = [
  [1, t('Mon')],
  [2, t('Tue')],
  [3, t('Wed')],
  [4, t('Thu')],
  [5, t('Fri')],
  [6, t('Sat')],
  [7, t('Sun')],
] as const

const ZONES = Intl.supportedValuesOf('timeZone')

const hours = z
  .string()
  .trim()
  .refine(
    (v) => v === '' || (/^\d+$/.test(v) && Number(v) >= 1 && Number(v) <= 2000),
    t('Use whole hours from 1 to 2000, or leave it empty.'),
  )

const schema = z
  .object({
    timezone: z.string().trim().min(1, t('Time zone is required.')),
    work_days: z.array(z.number()).min(1, t('Choose at least one working day.')),
    day_start: z.string().min(1, t('Start time is required.')),
    day_end: z.string().min(1, t('End time is required.')),
    targets: z.object({ CRITICAL: hours, HIGH: hours, MEDIUM: hours, LOW: hours }),
  })
  .refine((v) => v.day_end > v.day_start, {
    path: ['day_end'],
    message: t('The working day must end after it starts.'),
  })
type Values = z.infer<typeof schema>

function toValues(rules: TicketRules): Values {
  const target = (p: TicketPriority) => {
    const value = rules.targets.find((t) => t.priority === p)?.target_hours
    return value == null ? '' : String(value)
  }
  return {
    timezone: rules.timezone,
    work_days: rules.work_days,
    day_start: rules.day_start.slice(0, 5),
    day_end: rules.day_end.slice(0, 5),
    targets: { CRITICAL: target('CRITICAL'), HIGH: target('HIGH'), MEDIUM: target('MEDIUM'), LOW: target('LOW') },
  }
}

function fromValues(v: Values): TicketRules {
  return {
    timezone: v.timezone.trim(),
    work_days: [...v.work_days].sort((a, b) => a - b),
    day_start: v.day_start,
    day_end: v.day_end,
    targets: PRIORITIES.map((priority) => ({
      priority,
      target_hours: v.targets[priority] === '' ? null : Number(v.targets[priority]),
    })),
  }
}

function TicketRulesPage() {
  const rules = useQuery(getTicketRulesOptions())
  return (
    <>
      <PageHeader
        title={t('Ticket rules')}
        description={t('Working hours and how long each priority may take. Due dates count working time only.')}
      />
      {rules.isPending ? (
        <div className="max-w-2xl space-y-4" aria-busy="true" aria-label={t('Loading')}>
          <Skeleton className="h-56 w-full rounded-xl" />
          <Skeleton className="h-40 w-full rounded-xl" />
        </div>
      ) : rules.isError ? (
        <ErrorState message={errorMessage(rules.error)} onRetry={() => void rules.refetch()} />
      ) : (
        <RulesForm rules={rules.data} />
      )}
    </>
  )
}

function RulesForm({ rules }: { rules: TicketRules }) {
  const { user } = Route.useRouteContext()
  const readOnly = !can(user, 'settings', 'update')
  const queryClient = useQueryClient()
  const save = useMutation(updateTicketRulesMutation())
  const form = useForm<Values>({ resolver: zodResolver(schema), defaultValues: toValues(rules) })

  const submit = form.handleSubmit(async (values) => {
    try {
      const saved = await save.mutateAsync({ body: fromValues(values) })
      form.reset(toValues(saved))
      await invalidate(queryClient, 'getTicketRules')
      toast.success(t('Ticket rules saved. New due dates use them.'))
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
      className="max-w-2xl space-y-6"
    >
      {readOnly && (
        <p role="status" className="rounded-lg border bg-muted/40 px-4 py-3 text-sm text-muted-foreground">{t('You can see these rules. Only people with the right to edit settings can change them.')}</p>
      )}
      <fieldset disabled={readOnly} className="space-y-6">
        <section aria-labelledby="hours-heading" className="space-y-4 rounded-xl border bg-card p-4 sm:p-6">
          <h2 id="hours-heading" className="font-medium">{t('Working hours')}</h2>
          <FormField
            control={form.control}
            name="timezone"
            label={t('Time zone')}
            list="time-zones"
            autoComplete="off"
            description={t('For example Asia/Kolkata or Europe/London.')}
          />
          <datalist id="time-zones">
            {ZONES.map((zone) => (
              <option key={zone} value={zone} />
            ))}
          </datalist>
          <Controller
            control={form.control}
            name="work_days"
            render={({ field, fieldState }) => (
              <fieldset className="space-y-2">
                <legend className="text-sm font-medium">{t('Working days')}</legend>
                <div className="flex flex-wrap gap-2">
                  {DAYS.map(([day, label]) => (
                    <label
                      key={day}
                      className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border px-3 text-sm has-[[data-checked]]:border-primary has-[[data-checked]]:bg-primary/5"
                    >
                      <Checkbox
                        checked={field.value.includes(day)}
                        disabled={readOnly}
                        onCheckedChange={(checked) =>
                          field.onChange(
                            checked ? [...field.value, day] : field.value.filter((d) => d !== day),
                          )
                        }
                      />
                      {label}
                    </label>
                  ))}
                </div>
                {fieldState.error && <FieldError errors={[fieldState.error]} />}
              </fieldset>
            )}
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField control={form.control} name="day_start" label={t('Day starts')} type="time" />
            <FormField control={form.control} name="day_end" label={t('Day ends')} type="time" />
          </div>
        </section>
        <section aria-labelledby="targets-heading" className="space-y-4 rounded-xl border bg-card p-4 sm:p-6">
          <div className="space-y-1">
            <h2 id="targets-heading" className="font-medium">{t('Time to resolve')}</h2>
            <p className="text-sm text-muted-foreground">{t('Working hours per priority. Leave a priority empty for no due date.')}</p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            {PRIORITIES.map((priority) => (
              <FormField
                key={priority}
                control={form.control}
                name={`targets.${priority}`}
                label={t('{{priority}} (hours)', { priority: PRIORITY_LABEL[priority] })}
                inputMode="numeric"
                placeholder={t('No due date')}
              />
            ))}
          </div>
        </section>
      </fieldset>
      {!readOnly && (
        <div className="flex justify-end">
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? t('Saving...') : t('Save rules')}
          </Button>
        </div>
      )}
    </form>
  )
}
