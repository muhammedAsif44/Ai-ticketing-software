import { t } from '@/lib/i18n'
import { Paperclip, X } from 'lucide-react'
import { type ChangeEvent, useId, useRef } from 'react'
import { Button } from '@/components/ui/button'
import { addPickedFiles, FILE_ACCEPT, formatSize, MAX_FILES } from '@/lib/tickets'

/** Files waiting to be sent, each with a remove button. Shows nothing when empty. */
export function FileChips({
  files,
  onRemove,
  label = t('Files to send'),
}: {
  files: File[]
  onRemove: (index: number) => void
  label?: string
}) {
  if (files.length === 0) return null
  return (
    <ul className="flex flex-wrap gap-2" aria-label={label}>
      {files.map((file, index) => (
        <li
          key={`${file.name}-${index}`}
          className="inline-flex max-w-full items-center gap-1 rounded-lg border bg-background py-1 pe-1 ps-2.5 text-xs"
        >
          <Paperclip className="size-3.5 shrink-0" aria-hidden />
          <span className="max-w-40 truncate">{file.name}</span>
          <span className="shrink-0 text-muted-foreground"><bdi dir="ltr">{formatSize(file.size)}</bdi></span>
          <button
            type="button"
            onClick={() => onRemove(index)}
            className="grid size-7 shrink-0 place-items-center rounded-md hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring"
            aria-label={t('Remove {{name}}', { name: file.name })}
          >
            <X className="size-3.5" aria-hidden />
          </button>
        </li>
      ))}
    </ul>
  )
}

/** A labelled "Attach files" button with the picked files under it. */
export function FilePicker({
  files,
  onChange,
  disabled = false,
}: {
  files: File[]
  onChange: (files: File[]) => void
  disabled?: boolean
}) {
  const inputRef = useRef<HTMLInputElement>(null)
  const hintId = useId()

  function add(event: ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(event.target.files ?? [])
    event.target.value = '' // so picking the same file again still fires
    onChange(addPickedFiles(files, picked))
  }

  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">{t('Files (optional)')}</p>
      <input
        ref={inputRef}
        type="file"
        multiple
        accept={FILE_ACCEPT}
        className="hidden"
        onChange={add}
        aria-label={t('Attach files')}
      />
      <FileChips files={files} onRemove={(index) => onChange(files.filter((_, i) => i !== index))} />
      <Button
        type="button"
        variant="outline"
        className="h-11 sm:h-9"
        disabled={disabled || files.length >= MAX_FILES}
        aria-describedby={hintId}
        onClick={() => inputRef.current?.click()}
      >
        <Paperclip aria-hidden />{t('Attach files')}</Button>
      <p id={hintId} className="text-xs text-muted-foreground">
        {t('Screenshots, PDF, Office files, zip or text. Up to {{max}} files, 10 MB each.', { max: MAX_FILES })}
      </p>
    </div>
  )
}
