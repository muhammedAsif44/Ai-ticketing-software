import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { CataloguePage } from '@/components/catalogue-page'
import {
  createServiceMutation,
  deleteServiceMutation,
  listServicesOptions,
  updateServiceMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { guardPage } from '@/lib/guards'
import { t } from '@/lib/i18n'
import { listQuery, listSearchSchema } from '@/lib/list-search'

export const Route = createFileRoute('/_app/settings/services')({
  validateSearch: listSearchSchema,
  beforeLoad: guardPage('/settings/services'),
  component: ServicesPage,
})

function ServicesPage() {
  const { user } = Route.useRouteContext()
  const search = Route.useSearch()
  const entries = useQuery({ ...listServicesOptions({ query: listQuery(search) }), placeholderData: keepPreviousData })
  const create = useMutation(createServiceMutation())
  const update = useMutation(updateServiceMutation())
  const remove = useMutation(deleteServiceMutation())

  return (
    <CataloguePage
      user={user}
      title={t('Services')}
      description={t('What a ticket is about, such as Email or Wi-Fi. Optional on the ticket form.')}
      text={{
        search: t('Search services'),
        create: t('New service'),
        add: t('Add service'),
        edit: t('Edit service'),
        empty: t('No services yet'),
        noMatch: t('No services match your search'),
        addFirst: t('Add the first one with New service.'),
      }}
      search={search}
      entries={entries}
      create={(body) => create.mutateAsync({ body })}
      update={(id, body) => update.mutateAsync({ path: { entry_id: id }, body })}
      remove={(id) => remove.mutateAsync({ path: { entry_id: id } })}
    />
  )
}
