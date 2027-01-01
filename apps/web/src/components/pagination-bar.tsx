import { t } from '@/lib/i18n'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Button } from '@/components/ui/button'

/** "21-40 of 75" with Previous and Next. Hidden when everything fits on one page. */
export function PaginationBar({
  page,
  pageSize,
  total,
  onPage,
}: {
  page: number
  pageSize: number
  total: number
  onPage: (page: number) => void
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize))
  if (pages === 1) return null
  const first = (page - 1) * pageSize + 1
  const last = Math.min(page * pageSize, total)
  return (
    <nav aria-label={t('Pages')} className="flex items-center justify-between gap-2 text-sm">
      <p className="text-muted-foreground tabular-nums">
        {t('{{first}}-{{last}} of {{total}}', { first, last, total })}
      </p>
      <div className="flex gap-2">
        <Button variant="outline" disabled={page <= 1} onClick={() => onPage(page - 1)}>
          <ChevronLeft aria-hidden />{t('Previous')}</Button>
        <Button variant="outline" disabled={page >= pages} onClick={() => onPage(page + 1)}>{t('Next')}<ChevronRight aria-hidden />
        </Button>
      </div>
    </nav>
  )
}
