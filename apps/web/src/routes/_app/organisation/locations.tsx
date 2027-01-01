import { t } from '@/lib/i18n'
import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { DirectoryPage } from '@/components/directory-page'
import {
  createLocationMutation,
  listLocationsOptions,
  updateLocationMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { can } from '@/lib/auth'
import { guardPage } from '@/lib/guards'
import { listQuery, listSearchSchema } from '@/lib/list-search'
import { ORGANISATION_QUERIES } from '@/lib/organisation'

export const Route = createFileRoute('/_app/organisation/locations')({
  validateSearch: listSearchSchema,
  beforeLoad: guardPage('/organisation/locations'),
  component: LocationsPage,
})

function LocationsPage() {
  const { user } = Route.useRouteContext()
  const search = Route.useSearch()
  const entries = useQuery({
    ...listLocationsOptions({ query: listQuery(search) }),
    placeholderData: keepPreviousData,
  })
  const create = useMutation(createLocationMutation())
  const update = useMutation(updateLocationMutation())

  return (
    <DirectoryPage
      title={t('Locations')}
      description={t('Offices and sites where people are.')}
      text={{
        search: t('Search locations'),
        create: t('New location'),
        add: t('Add location'),
        edit: t('Edit location'),
        empty: t('No locations yet'),
        noMatch: t('No locations match your search'),
        addFirst: t('Add the first one with New location.'),
      }}
      countLabel={t('People')}
      countOf={(entry) => entry.people}
      queries={ORGANISATION_QUERIES}
      search={search}
      entries={entries}
      canCreate={can(user, 'organisation', 'create')}
      canUpdate={can(user, 'organisation', 'update')}
      create={(body) => create.mutateAsync({ body })}
      update={(id, body) => update.mutateAsync({ path: { entry_id: id }, body })}
    />
  )
}
