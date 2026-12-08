import { clsx } from 'clsx'
import { CircleAlert, Eye, EyeOff, Loader2, type LucideIcon } from 'lucide-react'
import {
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  useState,
} from 'react'

/*
 * Building blocks styled like the web app (frontend/src/shared/ui and the
 * login page), so both front ends share one look. Colours come from the
 * semantic tokens, so they follow the dark app theme or a `.light` scope.
 */

export function Spinner({ className }: { className?: string }) {
  return <Loader2 aria-label="Loading" className={clsx('size-4 animate-spin', className)} />
}

type CtaButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  icon?: LucideIcon
  label: string
  loading?: boolean
}

/** Figma "Button" (primary): full width, 44 px, 8 px radius, centred label. */
export function CtaButton({
  className,
  disabled,
  icon: IconCmp,
  label,
  loading = false,
  type = 'button',
  ...props
}: CtaButtonProps) {
  return (
    <button
      className={clsx(
        'group bg-primary border-primary text-primary-foreground relative flex h-11 w-full items-center justify-center gap-2 overflow-hidden rounded-lg border px-[18px] text-base font-medium shadow-xs transition-[transform,background-color,opacity] active:scale-[0.98]',
        'hover:bg-primary/90 focus-visible:ring-ring focus-visible:ring-4 focus-visible:outline-none disabled:opacity-60',
        className,
      )}
      disabled={disabled || loading}
      type={type}
      {...props}
    >
      {loading ? <Spinner /> : null}
      <span>{label}</span>
      {IconCmp && !loading ? (
        <IconCmp className="size-4 transition-transform duration-200 group-hover:translate-x-0.5" />
      ) : null}
    </button>
  )
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  loading?: boolean
  variant?: 'default' | 'destructive' | 'ghost' | 'outline' | 'secondary'
}

/** shadcn Button of the web, size "lg" (h-10, rounded-md). */
export function Button({
  children,
  className,
  disabled,
  loading = false,
  type = 'button',
  variant = 'default',
  ...props
}: ButtonProps) {
  return (
    <button
      className={clsx(
        'inline-flex h-10 shrink-0 items-center justify-center gap-1.5 rounded-lg border border-transparent px-4 text-sm font-medium whitespace-nowrap transition-all outline-none select-none',
        'focus-visible:border-ring focus-visible:ring-ring/50 focus-visible:ring-3 disabled:pointer-events-none disabled:opacity-50',
        variant === 'default' && 'bg-primary text-primary-foreground active:bg-primary/80',
        variant === 'secondary' && 'bg-secondary text-foreground active:bg-secondary/80',
        variant === 'outline' &&
          'border-border bg-background text-foreground active:bg-muted hover:bg-muted',
        variant === 'ghost' && 'active:bg-muted',
        variant === 'destructive' &&
          'bg-destructive hover:bg-destructive/90 active:bg-destructive/25 focus-visible:ring-destructive/30 text-white',
        className,
      )}
      disabled={disabled || loading}
      type={type}
      {...props}
    >
      {loading ? <Spinner /> : null}
      {children}
    </button>
  )
}

type TextInputProps = InputHTMLAttributes<HTMLInputElement> & {
  error?: null | string
  /** Leading icon inside the field (Figma: mail icon on the e-mail field). */
  icon?: LucideIcon
  suffix?: ReactNode
}

/** Figma "Input field": #f9faff fill, 1 px border, 8 px radius, 44 px high. */
export function TextInput({
  className,
  error,
  icon: LeadIcon,
  id,
  suffix,
  ...props
}: TextInputProps) {
  return (
    <div className={className}>
      <div className="relative">
        {LeadIcon ? (
          <LeadIcon
            aria-hidden
            className="text-muted-foreground pointer-events-none absolute top-1/2 left-3.5 size-5 -translate-y-1/2"
          />
        ) : null}
        <input
          aria-describedby={error ? `${id}-error` : undefined}
          aria-invalid={Boolean(error)}
          className={clsx(
            'bg-input text-foreground placeholder:text-muted-foreground h-11 w-full rounded-lg border px-3.5 text-base shadow-xs transition-[border-color,box-shadow] outline-none',
            'focus-visible:border-primary/50 focus-visible:ring-ring focus-visible:ring-4',
            error ? 'border-destructive ring-destructive/15 ring-4' : 'border-border',
            LeadIcon ? 'pl-11' : undefined,
            suffix ? 'pr-12' : undefined,
          )}
          id={id}
          {...props}
        />
        {suffix ? (
          <div className="absolute inset-y-0 right-1 flex items-center">{suffix}</div>
        ) : null}
      </div>
      {error ? (
        <p
          className="text-destructive mt-1.5 animate-[fade-in_150ms_ease-out] text-sm"
          id={`${id}-error`}
        >
          {error}
        </p>
      ) : null}
    </div>
  )
}

export function PasswordInput(props: Omit<TextInputProps, 'suffix' | 'type'>) {
  const [visible, setVisible] = useState(false)
  const EyeIcon = visible ? EyeOff : Eye
  return (
    <TextInput
      {...props}
      suffix={
        <button
          aria-label={visible ? 'Hide password' : 'Show password'}
          className="text-muted-foreground flex size-10 items-center justify-center rounded-lg"
          onClick={() => setVisible((v) => !v)}
          type="button"
        >
          <EyeIcon className="size-[18px]" />
        </button>
      }
      type={visible ? 'text' : 'password'}
    />
  )
}

export function FieldLabel({ children, htmlFor }: { children: ReactNode; htmlFor: string }) {
  return (
    <label className="text-foreground mb-1.5 block text-base font-medium" htmlFor={htmlFor}>
      {children}
    </label>
  )
}

/** Alert variant="destructive" of the web. */
export function ErrorAlert({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div
      className={clsx(
        'bg-destructive/5 border-destructive/20 text-destructive grid animate-[fade-in_150ms_ease-out] grid-cols-[auto_1fr] gap-x-2.5 rounded-lg border px-4 py-3 text-left text-sm',
        className,
      )}
      role="alert"
    >
      <CircleAlert className="size-4 translate-y-0.5" />
      <p>{children}</p>
    </div>
  )
}

export function FullScreenSpinner() {
  return (
    <div className="bg-background text-muted-foreground flex min-h-dvh items-center justify-center">
      <Spinner className="size-6" />
    </div>
  )
}

/** Loading placeholder block (shadcn Skeleton). */
export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={clsx('bg-muted animate-pulse rounded-lg', className)} />
}

/** Error state for a failed query, with a retry. */
export function QueryError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="space-y-3">
      <ErrorAlert>{message}</ErrorAlert>
      <Button onClick={onRetry} variant="outline">
        Try again
      </Button>
    </div>
  )
}
