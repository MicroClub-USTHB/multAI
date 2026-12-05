import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from 'react'

import { clsx } from 'clsx'
import { LoaderCircle } from 'lucide-react'

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  loading?: boolean
  variant?: 'danger' | 'ghost' | 'primary' | 'secondary'
}

export function Button({
  children,
  className,
  disabled,
  loading = false,
  type = 'button',
  variant = 'primary',
  ...props
}: ButtonProps) {
  return (
    <button
      className={clsx(
        'inline-flex h-12 items-center justify-center gap-2 rounded-2xl px-5 text-[15px] font-semibold transition active:scale-[0.98] disabled:opacity-50 disabled:active:scale-100',
        variant === 'primary' && 'bg-brand hover:bg-brand-strong text-white',
        variant === 'secondary' && 'bg-surface-2 text-fg',
        variant === 'ghost' && 'text-brand',
        variant === 'danger' && 'bg-danger/10 text-danger',
        className,
      )}
      disabled={disabled || loading}
      type={type}
      {...props}
    >
      {loading ? <LoaderCircle aria-hidden className="size-5 animate-spin" /> : null}
      {children}
    </button>
  )
}

type FieldProps = InputHTMLAttributes<HTMLInputElement> & { label: string }

export function TextField({ className, id, label, ...props }: FieldProps) {
  const inputId = id ?? props.name
  return (
    <label className={clsx('flex flex-col gap-1.5', className)} htmlFor={inputId}>
      <span className="text-muted text-sm font-medium">{label}</span>
      <input
        className="border-line bg-surface text-fg placeholder:text-muted/70 focus:border-brand focus:ring-brand/20 h-12 rounded-2xl border px-4 text-base outline-none focus:ring-2"
        id={inputId}
        {...props}
      />
    </label>
  )
}

export function Spinner({ className }: { className?: string }) {
  return (
    <LoaderCircle
      aria-label="Chargement"
      className={clsx('text-brand size-6 animate-spin', className)}
    />
  )
}

export function FullScreenSpinner() {
  return (
    <div className="flex h-full min-h-dvh items-center justify-center">
      <Spinner className="size-8" />
    </div>
  )
}

export function ErrorNotice({ message }: { message: null | string | undefined }) {
  if (!message) return null
  return (
    <p className="bg-danger/10 text-danger rounded-2xl px-4 py-3 text-sm" role="alert">
      {message}
    </p>
  )
}

export function EmptyState({
  action,
  icon,
  text,
  title,
}: {
  action?: ReactNode
  icon: ReactNode
  text: string
  title: string
}) {
  return (
    <div className="flex flex-col items-center gap-3 px-8 py-16 text-center">
      <div className="bg-brand/10 text-brand flex size-16 items-center justify-center rounded-3xl">
        {icon}
      </div>
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="text-muted max-w-xs text-sm">{text}</p>
      {action}
    </div>
  )
}

export function ScreenHeader({ action, title }: { action?: ReactNode; title: string }) {
  return (
    <header className="pt-safe border-line/60 bg-bg/90 sticky top-0 z-10 border-b backdrop-blur">
      <div className="flex h-14 items-center justify-between px-4">
        <h1 className="text-xl font-bold">{title}</h1>
        {action}
      </div>
    </header>
  )
}
