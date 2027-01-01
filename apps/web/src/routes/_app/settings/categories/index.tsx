import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { createFileRoute, Link } from '@tanstack/react-router'
import { CataloguePage } from '@/components/catalogue-page'
import {
  createCategoryMutation,
  deleteCategoryMutation,
  listCategoriesOptions,
  updateCategoryMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { localName } from '@/lib/catalogue'
import { guardPage } from '@/lib/guards'
import { t } from '@/lib/i18n'
import { listQuery, listSearchSchema } from '@/lib/list-search'

export const Route = createFileRoute('/_app/settings/categories/')({
  validateSearch: listSearchSchema,
  beforeLoad: guardPage('/settings/categories'),
  component: CategoriesPage,
})

function CategoriesPage() {
  const { user } = Route.useRouteContext()
  const search = Route.useSearch()
  const entries = useQuery({ ...listCategoriesOptions({ query: listQuery(search) }), placeholderData: keepPreviousData })
  const create = useMutation(createCategoryMutation())
  const update = useMutation(updateCategoryMutation())
  const remove = useMutation(deleteCategoryMutation())

  return (
    <CataloguePage
      user={user}
      title={t('Categories')}
      description={t('The main groups for tickets. Open one to manage its subcategories.')}
      text={{
        search: t('Search categories'),
        create: t('New category'),
        add: t('Add category'),
        edit: t('Edit category'),
        empty: t('No categories yet'),
        noMatch: t('No categories match your search'),
        addFirst: t('Add the first one with New category.'),
      }}
      renderName={(category) => (
        <Link to="/settings/categories/$categoryId" params={{ categoryId: category.id }} className="hover:underline">
          {localName(category)}
        </Link>
      )}
      search={search}
      entries={entries}
      create={(body) => create.mutateAsync({ body })}
      update={(id, body) => update.mutateAsync({ path: { entry_id: id }, body })}
      remove={(id) => remove.mutateAsync({ path: { entry_id: id } })}
    />
  )
}
