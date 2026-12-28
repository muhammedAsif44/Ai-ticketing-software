import type { QueryClient } from '@tanstack/react-query'

/**
 * Mark every cached list or detail from these endpoints as stale, whatever
 * its page or filters, so the screen loads it again.
 *
 *   invalidate(queryClient, 'listCustomers', 'getCustomer')
 *
 * The names are the generated function names (generated query keys start
 * with { _id: '<name>' }).
 */
export function invalidate(queryClient: QueryClient, ...ids: string[]): Promise<void> {
  return queryClient.invalidateQueries({
    predicate: (query) => {
      const first = query.queryKey[0]
      return typeof first === 'object' && first !== null && '_id' in first && ids.includes(String(first._id))
    },
  })
}
