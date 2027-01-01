import { useFormContext, useWatch } from 'react-hook-form'
import { SelectField } from '@/components/form-field'
import type { TicketDetail, TicketOptions } from '@/lib/api/gen'
import { choiceItems } from '@/lib/catalogue'
import { t } from '@/lib/i18n'
import { NONE } from '@/lib/organisation'
import { type ClassificationValues, isIncident } from '@/lib/ticket-classification'
import { LEVEL_LABEL, REQUEST_TYPE_LABEL } from '@/lib/tickets'

/**
 * Request type, category, subcategory, service and issue type, plus impact and
 * urgency for staff. Use inside a FormProvider whose values include
 * ClassificationValues.
 */
export function ClassificationFields({
  options,
  staff,
  ticket,
}: {
  options: TicketOptions
  staff: boolean
  ticket?: TicketDetail
}) {
  const { control, setValue } = useFormContext<ClassificationValues>()
  const [requestType, categoryId] = useWatch({ control, name: ['request_type', 'category_id'] })
  const category = options.categories.find((c) => c.id === categoryId)
  const unsure = staff ? t('Not set') : t('Not sure')
  const { [NONE]: notCategorised, ...categories } = choiceItems(
    options.categories,
    t('Not categorised'),
    ticket?.category,
  )
  // A requester has to choose, once the organisation has categories.
  const mustChoose = !staff && Object.keys(categories).length > 0
  const subcategories = choiceItems(
    category?.subcategories,
    unsure,
    ticket?.category?.id === categoryId ? ticket.subcategory : null,
  )
  const hasSubcategories = Object.keys(subcategories).length > 1

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <SelectField
        control={control}
        name="request_type"
        label={t('Request type')}
        items={REQUEST_TYPE_LABEL}
        placeholder={t('Choose a request type')}
        description={t('Incident: something is broken. Service request: you need something new.')}
      />
      {isIncident(requestType) && (
        <SelectField
          control={control}
          name="issue_type_id"
          label={t('Issue type (optional)')}
          items={choiceItems(options.issue_types, unsure, ticket?.issue_type)}
        />
      )}
      <SelectField
        control={control}
        name="category_id"
        label={t('Category')}
        items={mustChoose ? categories : { [NONE]: notCategorised, ...categories }}
        placeholder={t('Choose a category')}
        onChange={() => setValue('subcategory_id', NONE)}
      />
      {hasSubcategories && (
        <SelectField
          control={control}
          name="subcategory_id"
          label={t('Subcategory (optional)')}
          items={subcategories}
        />
      )}
      <SelectField
        control={control}
        name="service_id"
        label={t('Service (optional)')}
        items={choiceItems(options.services, unsure, ticket?.service)}
      />
      {staff && (
        <div className="grid gap-4 sm:col-span-2 sm:grid-cols-2">
          <SelectField
            control={control}
            name="impact"
            label={t('Impact')}
            items={LEVEL_LABEL}
            description={t('How many people are affected.')}
          />
          <SelectField
            control={control}
            name="urgency"
            label={t('Urgency')}
            items={LEVEL_LABEL}
            description={t('How soon they need it.')}
          />
          <p className="text-sm text-muted-foreground sm:col-span-2">
            {ticket?.triage?.overridden
              ? t('The priority was set by hand, so impact and urgency do not change it.')
              : t('Impact and urgency set the priority and the due date.')}
          </p>
        </div>
      )}
    </div>
  )
}
