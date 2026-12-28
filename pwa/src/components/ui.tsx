import { clsx } from 'clsx'
import {
  ChevronLeft,
  ChevronRight,
  CircleAlert,
  Eye,
  EyeOff,
  Loader2,
  type LucideIcon,
} from 'lucide-react'
import {
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type Ref,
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
  /** White button on a primary background (onboarding). */
  inverted?: boolean
  label: string
  loading?: boolean
}

/** Figma "Button" (primary): full width, 44 px, 8 px radius, centred label. */
export function CtaButton({
  className,
  disabled,
  icon: IconCmp,
  inverted = false,
  label,
  loading = false,
  type = 'button',
  ...props
}: CtaButtonProps) {
  return (
    <button
      className={clsx(
        'group relative flex h-11 w-full items-center justify-center gap-2 overflow-hidden rounded-lg border px-[18px] text-base font-medium shadow-xs transition-[transform,background-color,opacity] active:scale-[0.98]',
        'focus-visible:ring-ring focus-visible:ring-4 focus-visible:outline-none disabled:opacity-60',
        inverted
          ? 'text-primary border-white bg-white hover:bg-white/90'
          : 'bg-primary border-primary text-primary-foreground hover:bg-primary/90',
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
  /** `sm`: Figma's compact card buttons (28 px, 12 px text). */
  size?: 'default' | 'lg' | 'sm'
  variant?: 'default' | 'destructive' | 'ghost' | 'outline' | 'secondary'
}

/** shadcn Button of the web, size "lg" (h-10, rounded-md). */
export function Button({
  children,
  className,
  disabled,
  loading = false,
  size = 'default',
  type = 'button',
  variant = 'default',
  ...props
}: ButtonProps) {
  return (
    <button
      className={clsx(
        'inline-flex shrink-0 items-center justify-center gap-1.5 border border-transparent font-medium whitespace-nowrap transition-all outline-none select-none',
        'focus-visible:border-ring focus-visible:ring-ring/50 focus-visible:ring-3 disabled:pointer-events-none disabled:opacity-50',
        size === 'sm'
          ? 'h-7 rounded-md px-2.5 text-xs'
          : size === 'lg'
            ? 'h-11 w-full rounded-lg px-4 text-base'
            : 'h-10 rounded-lg px-4 text-sm',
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
  ref?: Ref<HTMLInputElement>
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

/** Figma "Tabs": a muted strip; the active tab is cyan on a pale cyan chip. */
export function SegmentedTabs<T extends string>({
  onChange,
  options,
  value,
}: {
  onChange: (value: T) => void
  options: { label: string; value: T }[]
  value: T
}) {
  return (
    <div className="bg-muted flex w-full items-center gap-1 rounded-lg px-1.5 py-1" role="tablist">
      {options.map((option) => {
        const active = option.value === value
        return (
          <button
            aria-selected={active}
            className={clsx(
              'flex-1 rounded-md border px-2 py-1.5 text-sm font-medium whitespace-nowrap transition-colors',
              active
                ? 'bg-accent border-border text-accent-foreground'
                : 'text-muted-foreground hover:text-foreground border-transparent',
            )}
            key={option.value}
            onClick={() => onChange(option.value)}
            role="tab"
            type="button"
          >
            {option.label}
          </button>
        )
      })}
    </div>
  )
}

/** Figma round icon button (search, filter): muted fill, thin border. */
export function RoundIconButton({
  active = false,
  icon: Icon,
  label,
  onClick,
}: {
  active?: boolean
  icon: LucideIcon
  label: string
  onClick: () => void
}) {
  return (
    <button
      aria-label={label}
      aria-pressed={active}
      className={clsx(
        'flex size-10 items-center justify-center rounded-full border transition-colors active:scale-95',
        active
          ? 'bg-primary border-primary text-primary-foreground'
          : 'bg-muted border-border text-primary hover:bg-secondary',
      )}
      onClick={onClick}
      title={label}
      type="button"
    >
      <Icon className="size-6" strokeWidth={1.75} />
    </button>
  )
}

/** Figma pagination: Back, page numbers (current in primary), Next. */
export function Pagination({
  onPage,
  page,
  pages,
}: {
  onPage: (page: number) => void
  page: number
  pages: number
}) {
  if (pages <= 1) return null
  // At most 3 numbers around the current page, like the Figma strip.
  const start = Math.max(1, Math.min(page - 1, pages - 2))
  const numbers = Array.from({ length: Math.min(3, pages) }, (_, i) => start + i)
  const item =
    'flex h-10 min-w-10 items-center justify-center gap-1 rounded-md px-4 text-base transition-colors disabled:opacity-40'
  return (
    <nav aria-label="Pages" className="flex items-center justify-center gap-2 py-4">
      <button
        className={clsx(item, 'hover:bg-muted')}
        disabled={page === 1}
        onClick={() => onPage(page - 1)}
        type="button"
      >
        <ChevronLeft className="size-4" />
        Back
      </button>
      {numbers.map((n) => (
        <button
          aria-current={n === page ? 'page' : undefined}
          className={clsx(
            item,
            n === page
              ? 'bg-primary text-primary-foreground shadow-[0_4px_6px_rgba(0,0,0,0.08)]'
              : 'hover:bg-muted',
          )}
          key={n}
          onClick={() => onPage(n)}
          type="button"
        >
          {n}
        </button>
      ))}
      <button
        className={clsx(item, 'hover:bg-muted')}
        disabled={page === pages}
        onClick={() => onPage(page + 1)}
        type="button"
      >
        Next
        <ChevronRight className="size-4" />
      </button>
    </nav>
  )
}

/** Figma "Switch": 46 × 25, primary when on, with a sliding knob. */
export function Switch({
  checked,
  disabled,
  label,
  onChange,
}: {
  checked: boolean
  disabled?: boolean
  label: string
  onChange: (checked: boolean) => void
}) {
  return (
    <button
      aria-checked={checked}
      aria-label={label}
      className={clsx(
        'relative h-[25px] w-[46px] shrink-0 rounded-full border transition-colors duration-200 disabled:opacity-50',
        checked ? 'bg-primary border-primary' : 'bg-secondary border-border',
      )}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      role="switch"
      type="button"
    >
      <span
        className={clsx(
          'absolute top-1/2 left-[2px] size-[19px] -translate-y-1/2 rounded-full bg-white shadow-xs transition-transform duration-200 ease-[cubic-bezier(0.2,0.8,0.2,1)]',
          checked && 'translate-x-[21px]',
        )}
      />
    </button>
  )
}
