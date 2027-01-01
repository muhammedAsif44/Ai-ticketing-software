import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { createFileRoute, Link } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'
import { CataloguePage } from '@/components/catalogue-page'
import { ErrorState, ListSkeleton } from '@/components/page'
import { errorMessage } from '@/lib/api/client'
import type { CatalogueEntryOut } from '@/lib/api/gen'
import {
  createSubcategoryMutation,
  deleteSubcategoryMutation,
  getCategoryOptions,
  listSubcategoriesOptions,
  updateSubcategoryMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { localName } from '@/lib/catalogue'
import { guardPage } from '@/lib/guards'
import { t } from '@/lib/i18n'
import { listQuery, listSearchSchema } from '@/lib/list-search'

export const Route = createFileRoute('/_app/settings/categories/$categoryId')({
  validateSearch: listSearchSchema,
  beforeLoad: guardPage('/settings/categories'),
  component: CategoryPage,
})

function CategoryPage() {
  const { categoryId } = Route.useParams()
  const category = useQuery(getCategoryOptions({ path: { entry_id: categoryId } }))

  return (
    <>
      <Link
        to="/settings/categories"
        className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4 rtl:rotate-180" aria-hidden />
        {t('Categories')}
      </Link>
      {category.isPending ? (
        <ListSkeleton />
      ) : category.isError ? (
        <ErrorState message={errorMessage(category.error)} onRetry={() => void category.refetch()} />
      ) : (
        <Subcategories category={category.data} />
      )}
    </>
  )
}

function Subcategories({ category }: { category: CatalogueEntryOut }) {
  const { user } = Route.useRouteContext()
  const search = Route.useSearch()
  const path = { category_id: category.id }
  const entries = useQuery({
    ...listSubcategoriesOptions({ path, query: listQuery(search) }),
    placeholderData: keepPreviousData,
  })
  const create = useMutation(createSubcategoryMutation())
  const update = useMutation(updateSubcategoryMutation())
  const remove = useMutation(deleteSubcategoryMutation())

  return (
    <CataloguePage
      user={user}
      title={localName(category)}
      description={
        category.is_active
          ? t('Subcategories people can choose after this category.')
          : t('This category is deactivated, so new tickets cannot use it or its subcategories.')
      }
      text={{
        search: t('Search subcategories'),
        create: t('New subcategory'),
        add: t('Add subcategory'),
        edit: t('Edit subcategory'),
        empty: t('No subcategories yet'),
        noMatch: t('No subcategories match your search'),
        addFirst: t('Add the first one with New subcategory.'),
      }}
      search={search}
      entries={entries}
      create={(body) => create.mutateAsync({ path, body })}
      update={(id, body) => update.mutateAsync({ path: { entry_id: id }, body })}
      remove={(id) => remove.mutateAsync({ path: { entry_id: id } })}
    />
  )
}
