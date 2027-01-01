import { t } from '@/lib/i18n'
import { Eye, EyeOff } from 'lucide-react'
import { type ComponentProps, useState } from 'react'
import { type Control, Controller, type FieldPath, type FieldValues } from 'react-hook-form'
import { Button } from '@/components/ui/button'
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { cn } from '@/lib/utils'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Textarea } from '@/components/ui/textarea'

type FormFieldProps<T extends FieldValues> = {
  control: Control<T>
  name: FieldPath<T>
  label: string
  description?: string
} & Omit<ComponentProps<typeof Input>, 'name' | 'id' | 'defaultValue' | 'value'>

/**
 * Label + input + help text + error, wired to React Hook Form.
 * The label is linked to the input, and the error is announced to screen readers.
 * Password inputs get a button to show or hide what was typed.
 */
export function FormField<T extends FieldValues>({
  control,
  name,
  label,
  description,
  ...inputProps
}: FormFieldProps<T>) {
  const isPassword = inputProps.type === 'password'
  const [revealed, setRevealed] = useState(false)
  return (
    <Controller
      control={control}
      name={name}
      render={({ field, fieldState }) => {
        const id = `field-${name}`
        const describedBy = [
          description ? `${id}-description` : null,
          fieldState.error ? `${id}-error` : null,
        ]
          .filter(Boolean)
          .join(' ')
        return (
          <Field data-invalid={fieldState.invalid || undefined}>
            <FieldLabel htmlFor={id}>{label}</FieldLabel>
            <div className="relative">
              <Input
                {...inputProps}
                {...field}
                type={isPassword && revealed ? 'text' : inputProps.type}
                className={cn(inputProps.className, isPassword && 'pe-11')}
                value={(field.value as string | undefined) ?? ''}
                id={id}
                aria-invalid={fieldState.invalid || undefined}
                aria-describedby={describedBy || undefined}
              />
              {isPassword && (
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  className="absolute top-1/2 end-0.5 size-8 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                  aria-label={t('Show password')}
                  aria-pressed={revealed}
                  aria-controls={id}
                  onClick={() => setRevealed((shown) => !shown)}
                >
                  {revealed ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
                </Button>
              )}
            </div>
            {description && (
              <FieldDescription id={`${id}-description`}>{description}</FieldDescription>
            )}
            {fieldState.error && (
              <FieldError id={`${id}-error`} errors={[fieldState.error]} />
            )}
          </Field>
        )
      }}
    />
  )
}

type TextareaFieldProps<T extends FieldValues> = {
  control: Control<T>
  name: FieldPath<T>
  label: string
  description?: string
} & Omit<ComponentProps<typeof Textarea>, 'name' | 'id' | 'defaultValue' | 'value'>

/** Same as FormField, for longer text. */
export function TextareaField<T extends FieldValues>({
  control,
  name,
  label,
  description,
  ...textareaProps
}: TextareaFieldProps<T>) {
  return (
    <Controller
      control={control}
      name={name}
      render={({ field, fieldState }) => {
        const id = `field-${name}`
        return (
          <Field data-invalid={fieldState.invalid || undefined}>
            <FieldLabel htmlFor={id}>{label}</FieldLabel>
            <Textarea
              {...textareaProps}
              {...field}
              value={(field.value as string | undefined) ?? ''}
              id={id}
              aria-invalid={fieldState.invalid || undefined}
              aria-describedby={fieldState.error ? `${id}-error` : undefined}
            />
            {description && <FieldDescription>{description}</FieldDescription>}
            {fieldState.error && <FieldError id={`${id}-error`} errors={[fieldState.error]} />}
          </Field>
        )
      }}
    />
  )
}

type SelectFieldProps<T extends FieldValues> = {
  control: Control<T>
  name: FieldPath<T>
  label: string
  /** value -> text shown */
  items: Record<string, string>
  placeholder?: string
  description?: string
  disabled?: boolean
  /** Runs after the field has its new value, to adjust a field that depends on it. */
  onChange?: (value: string) => void
}

/** A labelled drop-down wired to React Hook Form. */
export function SelectField<T extends FieldValues>({
  control,
  name,
  label,
  items,
  placeholder = t('Choose...'),
  description,
  disabled,
  onChange,
}: SelectFieldProps<T>) {
  return (
    <Controller
      control={control}
      name={name}
      render={({ field, fieldState }) => {
        const id = `field-${name}`
        return (
          <Field data-invalid={fieldState.invalid || undefined}>
            <FieldLabel htmlFor={id}>{label}</FieldLabel>
            <Select
              items={items}
              value={(field.value as string | undefined) || null}
              onValueChange={(value) => {
                field.onChange(value ?? '')
                onChange?.(value ?? '')
              }}
              disabled={disabled}
            >
              <SelectTrigger
                id={id}
                ref={field.ref}
                onBlur={field.onBlur}
                className="w-full"
                aria-invalid={fieldState.invalid || undefined}
                aria-describedby={fieldState.error ? `${id}-error` : undefined}
              >
                <SelectValue placeholder={placeholder} />
              </SelectTrigger>
              <SelectContent>
                {Object.entries(items).map(([value, text]) => (
                  <SelectItem key={value} value={value}>
                    {text}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {description && <FieldDescription>{description}</FieldDescription>}
            {fieldState.error && <FieldError id={`${id}-error`} errors={[fieldState.error]} />}
          </Field>
        )
      }}
    />
  )
}
