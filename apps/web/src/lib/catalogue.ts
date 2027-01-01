import type { CatalogueOption, CatalogueRef } from '@/lib/api/gen'
import { language, t } from '@/lib/i18n'
import { optionItems } from '@/lib/organisation'

/** Queries to load again after categories, services or issue types change. */
export const CATALOGUE_QUERIES = [
  'listCategories',
  'getCategory',
  'listSubcategories',
  'listServices',
  'listIssueTypes',
  'getTicketOptions',
  'getTicket',
  'listTickets',
] as const

/** The name in the language on screen. Records without an Arabic name show their only one. */
export function localName(entry: { name: string; name_ar?: string }): string {
  return (language === 'ar' && entry.name_ar) || entry.name
}

/** Items for a form drop-down: active entries, plus the one the ticket already has. */
export function choiceItems(options: CatalogueOption[] = [], noneLabel: string, current?: CatalogueRef | null) {
  const named = (entry: CatalogueRef) => ({ id: entry.id, name: localName(entry) })
  const open = options.filter((o) => o.is_active || o.id === current?.id)
  return optionItems(open.map(named), noneLabel, current && named(current))
}

/** Items for a list filter: every entry, because old tickets keep deactivated ones. */
export function filterItems(options: CatalogueOption[] = [], anyLabel: string) {
  const named = (o: CatalogueOption) =>
    o.is_active ? localName(o) : t('{{name}} (deactivated)', { name: localName(o) })
  return optionItems(options.map((o) => ({ id: o.id, name: named(o) })), anyLabel)
}
