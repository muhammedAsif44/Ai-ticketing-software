import { t } from '@/lib/i18n'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { type KeyboardEvent, useId, useState } from 'react'
import { type Control, Controller, type FieldPath, type FieldValues } from 'react-hook-form'
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { listTagsOptions } from '@/lib/api/gen/@tanstack/react-query.gen'
import { cleanTag, MAX_TAGS } from '@/lib/tickets'

/**
 * Tags as removable chips plus a text box. Enter or a comma adds the typed
 * tag; Backspace in an empty box removes the last one. Known tags are
 * suggested as you type.
 */
export function TagInput({
  id,
  value,
  onChange,
  describedBy,
}: {
  id: string
  value: string[]
  onChange: (tags: string[]) => void
  describedBy?: string
}) {
  const [draft, setDraft] = useState('')
  const listId = useId()
  const search = cleanTag(draft)
  const suggestions = useQuery({
    ...listTagsOptions({ query: { search } }),
    enabled: search.length > 0,
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  })
  const full = value.length >= MAX_TAGS

  function add(raw: string) {
    const tag = cleanTag(raw)
    setDraft('')
    if (tag && !value.includes(tag) && !full) onChange([...value, tag])
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Enter' || event.key === ',') {
      event.preventDefault()
      add(draft)
    } else if (event.key === 'Backspace' && draft === '' && value.length > 0) {
      onChange(value.slice(0, -1))
    }
  }

  return (
    <div className="space-y-2">
      {value.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label={t('Chosen tags')}>
          {value.map((tag) => (
            <li
              key={tag}
              className="inline-flex max-w-full items-center gap-0.5 rounded-full bg-secondary py-0.5 pe-0.5 ps-2.5 text-xs font-medium text-secondary-foreground"
            >
              <span className="min-w-0 break-all">{tag}</span>
              <button
                type="button"
                onClick={() => onChange(value.filter((t) => t !== tag))}
                className="grid size-6 shrink-0 place-items-center rounded-full outline-none hover:bg-foreground/10 focus-visible:ring-2 focus-visible:ring-ring"
                aria-label={t('Remove tag {{tag}}', { tag })}
              >
                <X className="size-3.5" aria-hidden />
              </button>
            </li>
          ))}
        </ul>
      )}
      <Input
        id={id}
        list={listId}
        value={draft}
        onChange={(event) => {
          const text = event.target.value
          // A pasted "a, b, c" becomes three tags.
          if (text.includes(',')) {
            const parts = text.split(',')
            const last = parts.pop() ?? ''
            const added = parts.map(cleanTag).filter((t) => t && !value.includes(t))
            onChange([...value, ...new Set(added)].slice(0, MAX_TAGS))
            setDraft(last)
          } else {
            setDraft(text)
          }
        }}
        onKeyDown={onKeyDown}
        onBlur={() => draft.trim() && add(draft)}
        placeholder={full ? t('Up to {{max}} tags', { max: MAX_TAGS }) : t('Type a tag, then press Enter')}
        disabled={full}
        aria-describedby={describedBy}
        autoComplete="off"
      />
      <datalist id={listId}>
        {(suggestions.data ?? [])
          .filter((t) => !value.includes(t))
          .map((t) => (
            <option key={t} value={t} />
          ))}
      </datalist>
    </div>
  )
}

/** TagInput with a label and help text, for a form that has a `tags` list. */
export function TagsField<T extends FieldValues>({
  control,
  name,
}: {
  control: Control<T>
  name: FieldPath<T>
}) {
  return (
    <Controller
      control={control}
      name={name}
      render={({ field, fieldState }) => {
        const id = `field-${name}`
        return (
          <Field data-invalid={fieldState.invalid || undefined}>
            <FieldLabel htmlFor={id}>{t('Tags (optional)')}</FieldLabel>
            <TagInput
              id={id}
              value={field.value as string[]}
              onChange={field.onChange}
              describedBy={`${id}-description`}
            />
            <FieldDescription id={`${id}-description`}>
              {t('Short words such as login or payment. Up to {{max}}.', { max: MAX_TAGS })}
            </FieldDescription>
            {fieldState.error && <FieldError errors={[fieldState.error]} />}
          </Field>
        )
      }}
    />
  )
}
