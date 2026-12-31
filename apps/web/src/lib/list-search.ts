import { z } from 'zod'

export type ListStatus = 'active' | 'inactive' | 'all'

/**
 * Search part of the URL for list pages: ?page=2&search=acme&status=all.
 * Every field is optional, so links can just say <Link to="/organisation/teams">.
 * Bad values (a hand-edited URL) fall back to the default instead of failing.
 */
export const listSearchSchema = z.object({
  page: z.number().int().min(1).optional().catch(undefined),
  search: z.string().max(100).optional().catch(undefined),
  status: z.enum(['active', 'inactive', 'all']).optional().catch(undefined),
})

export type ListSearch = z.infer<typeof listSearchSchema>

export const PAGE_SIZE = 20

/** The query the API expects, with the defaults filled in. */
export function listQuery(search: ListSearch) {
  return {
    page: search.page ?? 1,
    page_size: PAGE_SIZE,
    search: search.search ?? '',
    status: search.status ?? 'active',
  } as const
}
