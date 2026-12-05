import { clsx } from 'clsx'
import {
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  useState,
} from 'react'

import { Icon, type IconName } from './icons'

/** Material CircularProgressIndicator (indeterminate). */
export function CircularProgress({
  className,
  size = 20,
  strokeWidth = 2,
}: {
  className?: string
  size?: number
  strokeWidth?: number
}) {
  const r = 12 - strokeWidth / 2
  return (
    <svg
      aria-label="Chargement"
      className={clsx('animate-spin', className)}
      height={size}
      role="progressbar"
      viewBox="0 0 24 24"
      width={size}
    >
      <circle
        cx="12"
        cy="12"
        fill="none"
        r={r}
        stroke="currentColor"
        strokeDasharray={`${Math.PI * r * 1.4} ${Math.PI * r * 2}`}
        strokeLinecap="butt"
        strokeWidth={strokeWidth}
      />
    </svg>
  )
}

type ElevatedButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  icon?: IconName
  label: string
  loading?: boolean
}

/**
 * The auth-screen primary button: ElevatedButton, 52 high, pill shape, label in
 * titleMedium bold + trailing 18px icon, spinner (20px, stroke 2) while loading.
 */
export function ElevatedButton({
  className,
  disabled,
  icon,
  label,
  loading = false,
  type = 'button',
  ...props
}: ElevatedButtonProps) {
  return (
    <button
      className={clsx(
        'bg-primary-accent flex h-[52px] w-full items-center justify-center gap-2 rounded-full text-white transition-[opacity,filter] active:brightness-110',
        'disabled:bg-primary-accent/40 disabled:text-white/70',
        className,
      )}
      disabled={disabled || loading}
      type={type}
      {...props}
    >
      {loading ? (
        <CircularProgress />
      ) : (
        <>
          <span className="t-title-medium font-bold tracking-[0.3px]">{label}</span>
          {icon ? <Icon name={icon} size={18} /> : null}
        </>
      )}
    </button>
  )
}

type TextInputProps = InputHTMLAttributes<HTMLInputElement> & {
  error?: null | string
  suffix?: ReactNode
}

/** TextFormField with the app's InputDecorationTheme (filled, radius 12, 16px padding). */
export function TextInput({ className, error, suffix, ...props }: TextInputProps) {
  return (
    <div className={className}>
      <div className="relative">
        <input
          aria-invalid={Boolean(error)}
          className={clsx(
            't-body-medium bg-input-fill text-primary-text placeholder:text-hint-text h-[56px] w-full rounded-md border px-4 outline-none placeholder:text-[14px]',
            error
              ? 'border-error focus:border-2 focus:px-[15px]'
              : 'border-input-border focus:border-primary-accent focus:border-2 focus:px-[15px]',
            suffix ? 'pr-12 focus:pr-[47px]' : undefined,
          )}
          {...props}
        />
        {suffix ? (
          <div className="absolute inset-y-0 right-1 flex items-center">{suffix}</div>
        ) : null}
      </div>
      {error ? <p className="text-error mt-2 px-3 text-[12px] leading-4">{error}</p> : null}
    </div>
  )
}

/** PasswordField (login/widgets/password_field.dart): eye toggle in neutral300, 20px. */
export function PasswordInput(props: Omit<TextInputProps, 'suffix' | 'type'>) {
  const [obscure, setObscure] = useState(true)
  return (
    <TextInput
      placeholder="••••••••"
      {...props}
      suffix={
        <button
          aria-label={obscure ? 'Show password' : 'Hide password'}
          className="flex size-12 items-center justify-center text-neutral-300"
          onClick={() => setObscure((v) => !v)}
          type="button"
        >
          <Icon name={obscure ? 'visibilityOutlined' : 'visibilityOffOutlined'} size={20} />
        </button>
      }
      type={obscure ? 'password' : 'text'}
    />
  )
}

/** The 28x2 accent bar above every auth/onboarding title. */
export function AccentBar() {
  return <div className="bg-primary-accent h-[2px] w-7 rounded-[1px]" />
}

/** Field label: labelMedium in neutral200, 8px above the field. */
export function FieldLabel({ children, htmlFor }: { children: ReactNode; htmlFor: string }) {
  return (
    <label className="t-label-medium mb-2 block text-neutral-200" htmlFor={htmlFor}>
      {children}
    </label>
  )
}

/** Full-screen centered spinner on the app background. */
export function FullScreenSpinner() {
  return (
    <div className="bg-background text-primary-accent flex min-h-dvh items-center justify-center">
      <CircularProgress size={32} strokeWidth={3} />
    </div>
  )
}
