import { t } from '@/lib/i18n'
import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { DirectoryPage } from '@/components/directory-page'
import {
  createDepartmentMutation,
  listDepartmentsOptions,
  updateDepartmentMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { can } from '@/lib/auth'
import { guardPage } from '@/lib/guards'
import { listQuery, listSearchSchema } from '@/lib/list-search'
import { ORGANISATION_QUERIES } from '@/lib/organisation'

export const Route = createFileRoute('/_app/organisation/departments')({
  validateSearch: listSearchSchema,
  beforeLoad: guardPage('/organisation/departments'),
  component: DepartmentsPage,
})

function DepartmentsPage() {
  const { user } = Route.useRouteContext()
  const search = Route.useSearch()
  const entries = useQuery({
    ...listDepartmentsOptions({ query: listQuery(search) }),
    placeholderData: keepPreviousData,
  })
  const create = useMutation(createDepartmentMutation())
  const update = useMutation(updateDepartmentMutation())

  return (
    <DirectoryPage
      title={t('Departments')}
      description={t('Where people work. Tickets take the requester’s department.')}
      text={{
        search: t('Search departments'),
        create: t('New department'),
        add: t('Add department'),
        edit: t('Edit department'),
        empty: t('No departments yet'),
        noMatch: t('No departments match your search'),
        addFirst: t('Add the first one with New department.'),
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
