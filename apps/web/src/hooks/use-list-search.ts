import { useNavigate } from '@tanstack/react-router'
import { useCallback } from 'react'
import type { ListSearch } from '@/lib/list-search'

/** Change the search part of a list page's URL. Any change goes back to page 1. */
export function useSetListSearch() {
  const navigate = useNavigate()
  return useCallback(
    (next: Partial<ListSearch>) =>
      void navigate({
        to: '.',
        search: (prev) => ({ ...prev, page: undefined, ...next }),
        replace: true,
      }),
    [navigate],
  )
}
