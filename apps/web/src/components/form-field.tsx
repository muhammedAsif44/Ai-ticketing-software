import type { ComponentProps } from 'react'
import { type Control, Controller, type FieldPath, type FieldValues } from 'react-hook-form'
import { Field, FieldDescription, FieldError, FieldLabel } from '@/components/ui/field'
import { Input } from '@/components/ui/input'

type FormFieldProps<T extends FieldValues> = {
  control: Control<T>
  name: FieldPath<T>
  label: string
  description?: string
} & Omit<ComponentProps<typeof Input>, 'name' | 'id' | 'defaultValue' | 'value'>

/**
 * Label + input + help text + error, wired to React Hook Form.
 * The label is linked to the input, and the error is announced to screen readers.
 */
export function FormField<T extends FieldValues>({
  control,
  name,
  label,
  description,
  ...inputProps
}: FormFieldProps<T>) {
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
            <Input
              {...inputProps}
              {...field}
              value={(field.value as string | undefined) ?? ''}
              id={id}
              aria-invalid={fieldState.invalid || undefined}
              aria-describedby={describedBy || undefined}
            />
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
