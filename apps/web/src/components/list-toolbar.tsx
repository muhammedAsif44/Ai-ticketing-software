import { t } from '@/lib/i18n'
import { Search } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import type { ListStatus } from '@/lib/list-search'
import { cn } from '@/lib/utils'

/** Row above a list: search box plus any filters. Wraps on phones. */
export function ListToolbar({ children }: { children: ReactNode }) {
  return <div className="flex flex-col gap-2 sm:flex-row sm:items-center">{children}</div>
}

/** Search box that waits until typing pauses (300 ms) before searching. */
export function SearchInput({
  value,
  onChange,
  label,
}: {
  value: string
  onChange: (value: string) => void
  label: string
}) {
  const [text, setText] = useState(value)
  const [shown, setShown] = useState(value)

  // The URL changed from outside (Back button, a link): show its search text.
  // Done during render, not in an effect, so there is no extra render pass.
  if (value !== shown) {
    setShown(value)
    if (value !== text.trim()) setText(value)
  }

  useEffect(() => {
    if (text.trim() === value) return
    const timer = setTimeout(() => onChange(text.trim()), 300)
    return () => clearTimeout(timer)
  }, [text, value, onChange])

  return (
    <div className="relative w-full sm:max-w-xs">
      <Search
        className="pointer-events-none absolute top-1/2 start-2.5 size-4 -translate-y-1/2 text-muted-foreground"
        aria-hidden
      />
      <Input
        type="search"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder={label}
        aria-label={label}
        className="ps-8"
      />
    </div>
  )
}

const STATUS_ITEMS: Record<ListStatus, string> = {
  active: t('Active'),
  inactive: t('Deactivated'),
  all: t('All'),
}

export function StatusFilter({
  value,
  onChange,
}: {
  value: ListStatus
  onChange: (value: ListStatus) => void
}) {
  return (
    <FilterSelect
      label={t('Status')}
      items={STATUS_ITEMS}
      value={value}
      onChange={(v) => onChange(v as ListStatus)}
    />
  )
}

/** A small labelled drop-down for list filters. */
export function FilterSelect({
  label,
  items,
  value,
  onChange,
  className,
}: {
  label: string
  items: Record<string, string>
  value: string
  onChange: (value: string) => void
  className?: string
}) {
  return (
    <Select items={items} value={value} onValueChange={(v) => v !== null && onChange(String(v))}>
      <SelectTrigger aria-label={label} className={cn('w-full sm:w-40', className)}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {Object.entries(items).map(([key, text]) => (
          <SelectItem key={key} value={key}>
            {text}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
