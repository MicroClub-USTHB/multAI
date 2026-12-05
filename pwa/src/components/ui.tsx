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
  icon: LucideIcon
  label: string
  loading?: boolean
}

/**
 * The main call to action, like "Continue with MCDI" on the web login: a 48px
 * rounded-xl bar, label on the left and an icon chip on the right.
 */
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
        'group bg-primary text-primary-foreground flex h-12 w-full items-center justify-between rounded-xl px-5 text-[15px] font-semibold shadow-[0_8px_20px_-8px_rgba(0,1,44,0.6)] transition-all active:scale-[0.99]',
        'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#4f46e5] disabled:opacity-60',
        className,
      )}
      disabled={disabled || loading}
      type={type}
      {...props}
    >
      <span>{label}</span>
      <span className="bg-primary-foreground/10 ring-primary-foreground/20 flex size-8 items-center justify-center rounded-lg ring-1 transition-transform duration-200 group-active:scale-105">
        {loading ? <Spinner /> : <IconCmp className="size-4" />}
      </span>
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
        'inline-flex h-10 shrink-0 items-center justify-center gap-1.5 rounded-md border border-transparent px-3 text-sm font-medium whitespace-nowrap transition-all outline-none select-none',
        'focus-visible:border-ring focus-visible:ring-ring/50 focus-visible:ring-3 disabled:pointer-events-none disabled:opacity-50',
        variant === 'default' && 'bg-primary text-primary-foreground active:bg-primary/80',
        variant === 'secondary' && 'bg-secondary text-foreground active:bg-secondary/80',
        variant === 'outline' && 'border-border bg-background active:bg-muted',
        variant === 'ghost' && 'active:bg-muted',
        variant === 'destructive' &&
          'bg-destructive/15 text-destructive active:bg-destructive/25 focus-visible:ring-destructive/30',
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
  suffix?: ReactNode
}

export function TextInput({ className, error, id, suffix, ...props }: TextInputProps) {
  return (
    <div className={className}>
      <div className="relative">
        <input
          aria-describedby={error ? `${id}-error` : undefined}
          aria-invalid={Boolean(error)}
          className={clsx(
            'bg-card text-foreground placeholder:text-muted-foreground/70 h-12 w-full rounded-xl border px-4 text-[15px] shadow-xs transition-[color,box-shadow] outline-none',
            'focus-visible:border-ring focus-visible:ring-ring/50 focus-visible:ring-3',
            error ? 'border-destructive ring-destructive/20 ring-3' : 'border-input',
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
        <p className="text-destructive mt-1.5 text-[13px]" id={`${id}-error`}>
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
    <label className="text-foreground mb-1.5 block text-sm font-medium" htmlFor={htmlFor}>
      {children}
    </label>
  )
}

/** Alert variant="destructive" of the web. */
export function ErrorAlert({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div
      className={clsx(
        'bg-card text-destructive grid grid-cols-[auto_1fr] gap-x-2.5 rounded-lg border px-4 py-3 text-left text-sm',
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
