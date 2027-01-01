import { t } from '@/lib/i18n'
import type { ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { FieldGroup } from '@/components/ui/field'

/**
 * A dialog that holds one form: title, fields, Cancel and a submit button.
 * wide: for long forms; the dialog scrolls when taller than the screen.
 */
export function FormDialog({
  open,
  onOpenChange,
  title,
  description,
  submitLabel,
  pending,
  onSubmit,
  wide = false,
  children,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  description?: string
  submitLabel: string
  pending: boolean
  onSubmit: () => void
  wide?: boolean
  children: ReactNode
}) {
  return (
    <Dialog open={open} onOpenChange={(next) => !pending && onOpenChange(next)}>
      <DialogContent
        className={wide ? 'max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-2xl' : 'sm:max-w-md'}
      >
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          {description && <DialogDescription>{description}</DialogDescription>}
        </DialogHeader>
        <form
          noValidate
          onSubmit={(e) => {
            e.preventDefault()
            onSubmit()
          }}
          className="grid gap-4"
        >
          <FieldGroup>{children}</FieldGroup>
          <DialogFooter>
            <DialogClose render={<Button type="button" variant="outline" disabled={pending} />}>{t('Cancel')}</DialogClose>
            <Button type="submit" disabled={pending}>
              {pending ? t('Saving...') : submitLabel}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
