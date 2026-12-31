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
      title="Locations"
      description="Offices and sites where people are."
      noun="location"
      peopleLabel="People"
      search={search}
      entries={entries}
      canCreate={can(user, 'organisation', 'create')}
      canUpdate={can(user, 'organisation', 'update')}
      create={(body) => create.mutateAsync({ body })}
      update={(id, body) => update.mutateAsync({ path: { entry_id: id }, body })}
    />
  )
}
