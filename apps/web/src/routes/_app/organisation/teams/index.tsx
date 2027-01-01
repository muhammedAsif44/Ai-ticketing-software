import { t } from '@/lib/i18n'
import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { createFileRoute, Link } from '@tanstack/react-router'
import { DirectoryPage } from '@/components/directory-page'
import {
  createTeamMutation,
  listTeamsOptions,
  updateTeamMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { can } from '@/lib/auth'
import { guardPage } from '@/lib/guards'
import { listQuery, listSearchSchema } from '@/lib/list-search'
import { ORGANISATION_QUERIES } from '@/lib/organisation'

export const Route = createFileRoute('/_app/organisation/teams/')({
  validateSearch: listSearchSchema,
  beforeLoad: guardPage('/organisation/teams'),
  component: TeamsPage,
})

function TeamsPage() {
  const { user } = Route.useRouteContext()
  const search = Route.useSearch()
  const entries = useQuery({
    ...listTeamsOptions({ query: listQuery(search) }),
    placeholderData: keepPreviousData,
  })
  const create = useMutation(createTeamMutation())
  const update = useMutation(updateTeamMutation())

  return (
    <DirectoryPage
      title={t('Teams')}
      description={t('Support teams. Members see and work on their team’s tickets.')}
      text={{
        search: t('Search teams'),
        create: t('New team'),
        add: t('Add team'),
        edit: t('Edit team'),
        empty: t('No teams yet'),
        noMatch: t('No teams match your search'),
        addFirst: t('Add the first one with New team.'),
      }}
      countLabel={t('Members')}
      countOf={(entry) => entry.people}
      queries={ORGANISATION_QUERIES}
      withDescription
      renderName={(team) => (
        <Link to="/organisation/teams/$teamId" params={{ teamId: team.id }} className="hover:underline">
          {team.name}
        </Link>
      )}
      search={search}
      entries={entries}
      canCreate={can(user, 'organisation', 'create')}
      canUpdate={can(user, 'organisation', 'update')}
      create={(body) => create.mutateAsync({ body })}
      update={(id, body) => update.mutateAsync({ path: { team_id: id }, body })}
    />
  )
}
