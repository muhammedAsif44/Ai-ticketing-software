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
      title="Departments"
      description="Where people work. Tickets take the requester’s department."
      noun="department"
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
