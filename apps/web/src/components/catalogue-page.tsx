import { type DirectoryPageProps, DirectoryPage, type EntryInput } from '@/components/directory-page'
import type { CatalogueEntryCreate, CatalogueEntryOut, CurrentUser } from '@/lib/api/gen'
import { can } from '@/lib/auth'
import { CATALOGUE_QUERIES } from '@/lib/catalogue'
import { t } from '@/lib/i18n'

type CataloguePageProps = Pick<
  DirectoryPageProps<CatalogueEntryOut>,
  'title' | 'description' | 'text' | 'search' | 'entries' | 'renderName' | 'update'
> & {
  user: CurrentUser
  create: (body: CatalogueEntryCreate) => Promise<unknown>
  remove: (id: string) => Promise<unknown>
}

/** A list used on ticket forms: names in two languages, an order and a ticket count. */
export function CataloguePage({ user, create, remove, ...page }: CataloguePageProps) {
  return (
    <DirectoryPage
      {...page}
      bilingual
      countLabel={t('Tickets')}
      countOf={(entry) => entry.tickets}
      queries={CATALOGUE_QUERIES}
      canCreate={can(user, 'ticket_setup', 'create')}
      canUpdate={can(user, 'ticket_setup', 'update')}
      // The form always fills in the Arabic name; the API checks it again.
      create={({ name, name_ar = '', sort_order }: EntryInput) => create({ name, name_ar, sort_order })}
      remove={can(user, 'ticket_setup', 'delete') ? remove : undefined}
    />
  )
}
