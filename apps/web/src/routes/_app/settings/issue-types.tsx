import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { CataloguePage } from '@/components/catalogue-page'
import {
  createIssueTypeMutation,
  deleteIssueTypeMutation,
  listIssueTypesOptions,
  updateIssueTypeMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { guardPage } from '@/lib/guards'
import { t } from '@/lib/i18n'
import { listQuery, listSearchSchema } from '@/lib/list-search'

export const Route = createFileRoute('/_app/settings/issue-types')({
  validateSearch: listSearchSchema,
  beforeLoad: guardPage('/settings/issue-types'),
  component: IssueTypesPage,
})

function IssueTypesPage() {
  const { user } = Route.useRouteContext()
  const search = Route.useSearch()
  const entries = useQuery({ ...listIssueTypesOptions({ query: listQuery(search) }), placeholderData: keepPreviousData })
  const create = useMutation(createIssueTypeMutation())
  const update = useMutation(updateIssueTypeMutation())
  const remove = useMutation(deleteIssueTypeMutation())

  return (
    <CataloguePage
      user={user}
      title={t('Issue types')}
      description={t('What kind of problem an incident is, such as Slow or Not working.')}
      text={{
        search: t('Search issue types'),
        create: t('New issue type'),
        add: t('Add issue type'),
        edit: t('Edit issue type'),
        empty: t('No issue types yet'),
        noMatch: t('No issue types match your search'),
        addFirst: t('Add the first one with New issue type.'),
      }}
      search={search}
      entries={entries}
      create={(body) => create.mutateAsync({ body })}
      update={(id, body) => update.mutateAsync({ path: { entry_id: id }, body })}
      remove={(id) => remove.mutateAsync({ path: { entry_id: id } })}
    />
  )
}
