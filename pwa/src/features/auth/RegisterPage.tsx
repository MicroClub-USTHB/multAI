import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { CircleAlert, CircleCheck, Mail, Send, UserRound } from 'lucide-react'
import { type FormEvent, useEffect, useState } from 'react'

import type { MascotMood } from '../../components/brand/Mascot'

import { Dialog } from '../../components/Dialog'
import {
  Button,
  CtaButton,
  ErrorAlert,
  FieldLabel,
  PasswordInput,
  TextInput,
} from '../../components/ui'
import { updateName } from '../account/api'
import { type Credentials, fetchMe, meKey, register, resendOtp, verifyRegistration } from './api'
import { AuthFootnote, AuthHeading, AuthShell } from './AuthShell'
import { McidButton, OrDivider } from './McidButton'
import { useSession } from './session'
import {
  passwordStrength,
  validateConfirmPassword,
  validateEmail,
  validateNewPassword,
} from './validators'

const RESEND_COOLDOWN_S = 60

/** Sign-up in two steps: the account form, then the 6-digit code sent by email. */
export function RegisterPage() {
  const navigate = useNavigate()
  const { signedIn } = useSession()
  const [pending, setPending] = useState<Credentials | null>(null)
  const [name, setName] = useState('')
  const [mood, setMood] = useState<MascotMood>('idle')

  const finish = useMutation({
    // Register takes no name: save it on the new profile once signed in.
    mutationFn: async () => {
      if (name.trim()) await updateName(name).catch(() => undefined)
      return fetchMe()
    },
    onSuccess: async (me, _vars, _ctx, { client }) => {
      client.setQueryData(meKey, me)
      await signedIn()
      await navigate({ replace: true, to: me.user.is_onboarded ? '/' : '/enroll' })
    },
  })

  return (
    <AuthShell mood={finish.isError ? 'sad' : mood}>
      {pending ? (
        <OtpStep
          credentials={pending}
          onBack={() => setPending(null)}
          onVerified={() => finish.mutate()}
        />
      ) : (
        <RegisterForm
          name={name}
          onMood={setMood}
          onName={setName}
          onOtpSent={setPending}
          onSignedIn={() => finish.mutate()}
        />
      )}
      {finish.isError ? <ErrorAlert className="mt-4">{finish.error.message}</ErrorAlert> : null}
    </AuthShell>
  )
}

type FormErrors = {
  confirm?: null | string
  email?: null | string
  name?: null | string
  password?: null | string
}

function RegisterForm({
  name,
  onMood,
  onName,
  onOtpSent,
  onSignedIn,
}: {
  name: string
  onMood: (mood: MascotMood) => void
  onName: (name: string) => void
  onOtpSent: (credentials: Credentials) => void
  onSignedIn: () => void
}) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState<FormErrors>({})

  const mutation = useMutation({
    mutationFn: (credentials: Credentials) => register(credentials),
    onSuccess: (result, credentials) => {
      if (result.kind === 'otp') onOtpSent(credentials)
      else onSignedIn()
    },
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const next = {
      confirm: validateConfirmPassword(confirm, password),
      email: validateEmail(email.trim()),
      name: name.trim() ? null : 'Enter your name.',
      password: validateNewPassword(password),
    }
    setErrors(next)
    if (next.name || next.email || next.password || next.confirm) {
      onMood('sad')
      return
    }
    mutation.mutate({ email: email.trim(), password })
  }

  // Down at the name and e-mail, away from the passwords, sad on an error.
  const look = (mood: MascotMood) => ({
    onBlur: () => onMood(mutation.isError ? 'sad' : 'idle'),
    onFocus: () => onMood(mood),
  })

  return (
    <div className="stagger">
      <AuthHeading subtitle="Your memories are just a click away" title="Join the album" />

      <form className="space-y-4" noValidate onSubmit={submit}>
        <div>
          <FieldLabel htmlFor="name">Full Name</FieldLabel>
          <TextInput
            autoComplete="name"
            enterKeyHint="next"
            error={errors.name}
            icon={UserRound}
            id="name"
            onChange={(e) => onName(e.target.value)}
            placeholder="Your name"
            value={name}
            {...look('down')}
          />
        </div>
        <div>
          <FieldLabel htmlFor="email">Email</FieldLabel>
          <TextInput
            autoCapitalize="none"
            autoComplete="email"
            autoCorrect="off"
            enterKeyHint="next"
            error={errors.email}
            icon={Mail}
            id="email"
            inputMode="email"
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            spellCheck={false}
            type="email"
            value={email}
            {...look('down')}
          />
        </div>
        <div>
          <FieldLabel htmlFor="password">Password</FieldLabel>
          <PasswordInput
            autoComplete="new-password"
            enterKeyHint="next"
            error={errors.password}
            id="password"
            onChange={(e) => setPassword(e.target.value)}
            placeholder="enter your password"
            value={password}
            {...look('up')}
          />
          <PasswordStrength value={password} />
        </div>
        <div>
          <FieldLabel htmlFor="confirm">Confirm password</FieldLabel>
          <PasswordInput
            autoComplete="new-password"
            enterKeyHint="go"
            error={errors.confirm}
            id="confirm"
            onChange={(e) => setConfirm(e.target.value)}
            placeholder="re-enter the same password"
            value={confirm}
            {...look('up')}
          />
        </div>

        {mutation.isError ? <ErrorAlert>{mutation.error.message}</ErrorAlert> : null}

        <CtaButton className="!mt-9" label="Sign up" loading={mutation.isPending} type="submit" />
      </form>

      <AuthFootnote>
        Already have an account?{' '}
        <Link className="text-accent-foreground font-medium hover:underline" to="/login">
          Log in
        </Link>
      </AuthFootnote>

      {/* Not in Figma: Micro Club members can skip the form with MCID. */}
      <OrDivider />
      <McidButton label="Sign up with MCID" />
    </div>
  )
}

const STRENGTH = [
  { bar: 'bg-destructive', label: 'Weak' },
  { bar: 'bg-warning', label: 'Fair' },
  { bar: 'bg-primary', label: 'Good' },
  { bar: 'bg-success', label: 'Strong' },
]

/** 4 bars filled by the number of password rules met, with a one-word label. */
function PasswordStrength({ value }: { value: string }) {
  if (!value) return null
  const score = passwordStrength(value)
  const level = STRENGTH[Math.min(Math.max(score - 1, 0), 3)]
  const filled = Math.max(1, Math.min(score, 4))
  return (
    <div aria-live="polite" className="mt-2 flex items-center gap-3">
      <div aria-hidden className="flex flex-1 gap-1">
        {[0, 1, 2, 3].map((i) => (
          <div
            className={clsx(
              'h-1 flex-1 rounded-full transition-colors',
              i < filled ? level.bar : 'bg-secondary',
            )}
            key={i}
          />
        ))}
      </div>
      <span className="text-muted-foreground w-12 text-right text-xs font-medium">
        {level.label}
      </span>
    </div>
  )
}

/** Figma "OTP Screens": six joined boxes, resend through a confirm dialog. */
function OtpStep({
  credentials,
  onBack,
  onVerified,
}: {
  credentials: Credentials
  onBack: () => void
  onVerified: () => void
}) {
  const [otp, setOtp] = useState('')
  const [countdown, setCountdown] = useState(RESEND_COOLDOWN_S)
  const [dialog, setDialog] = useState<'confirm' | 'failed' | 'sent' | null>(null)

  useEffect(() => {
    if (countdown <= 0) return
    const id = setTimeout(() => setCountdown((s) => s - 1), 1000)
    return () => clearTimeout(id)
  }, [countdown])

  const verify = useMutation({
    mutationFn: (code: string) => verifyRegistration(credentials, code),
    onSuccess: onVerified,
  })

  const resend = useMutation({
    mutationFn: () => resendOtp(credentials.email),
    onError: () => setDialog('failed'),
    onSuccess: () => {
      verify.reset()
      setOtp('')
      setCountdown(RESEND_COOLDOWN_S)
      setDialog('sent')
    },
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (otp.length === 6) verify.mutate(otp)
  }

  return (
    <div className="stagger">
      <div className="mx-auto mb-6 max-w-[292px] text-center">
        <h1 className="text-primary text-3xl font-semibold">Verify your email</h1>
        <p className="font-heading text-muted-foreground mt-2 text-base font-medium">
          Please enter the 6 digit code we sent to{' '}
          <span className="text-foreground break-all">{credentials.email}</span>
        </p>
      </div>

      <form className="space-y-6" noValidate onSubmit={submit}>
        <div className="flex flex-col items-center gap-[15px]">
          {verify.isError ? (
            <p className="font-heading text-destructive text-sm font-medium" role="alert">
              {verify.error.message || 'Incorrect code. Please try again.'}
            </p>
          ) : null}
          <OtpInput
            error={verify.isError}
            onChange={(value) => {
              setOtp(value)
              if (verify.isError) verify.reset()
            }}
            value={otp}
          />
          <div className="font-heading text-center text-sm leading-[30px] font-medium">
            <p className="text-muted-foreground">Didn’t receive anything ?</p>
            <button
              className="text-accent-foreground font-bold underline underline-offset-2 disabled:no-underline disabled:opacity-60"
              disabled={countdown > 0 || resend.isPending}
              onClick={() => setDialog('confirm')}
              type="button"
            >
              {countdown > 0 ? `Resend code in ${countdown}s` : 'Resend code'}
            </button>
          </div>
        </div>

        <div className="space-y-2.5">
          <CtaButton
            className="disabled:bg-muted disabled:border-border disabled:text-muted-foreground disabled:opacity-100"
            disabled={otp.length !== 6}
            label={verify.isError ? 'Try again' : 'Verify'}
            loading={verify.isPending}
            type="submit"
          />
          <Button className="h-11 w-full text-base" onClick={onBack} variant="secondary">
            Change email
          </Button>
        </div>
      </form>

      {dialog === 'confirm' ? (
        <Dialog
          description={
            <>
              We’ll send a new 6-digit verification code to{' '}
              <span className="text-foreground font-medium">{maskEmail(credentials.email)}</span>.
              <br />
              Your previous code may no longer work.
            </>
          }
          footer={
            <>
              <Button onClick={() => setDialog(null)} variant="secondary">
                Cancel
              </Button>
              <Button loading={resend.isPending} onClick={() => resend.mutate()}>
                Resend
              </Button>
            </>
          }
          icon={Send}
          onClose={() => setDialog(null)}
          title="Resend code?"
        />
      ) : null}
      {dialog === 'sent' ? (
        <Dialog
          description="A new verification code has been sent to your email address."
          footer={<Button onClick={() => setDialog(null)}>Continue</Button>}
          icon={CircleCheck}
          onClose={() => setDialog(null)}
          title="Code sent"
          tone="success"
        />
      ) : null}
      {dialog === 'failed' ? (
        <Dialog
          description={
            resend.error?.message ||
            'We couldn’t send a new verification code to your email address. Please try again.'
          }
          footer={
            <>
              <Button onClick={() => setDialog(null)} variant="secondary">
                Cancel
              </Button>
              <Button loading={resend.isPending} onClick={() => resend.mutate()}>
                Try again
              </Button>
            </>
          }
          icon={CircleAlert}
          onClose={() => setDialog(null)}
          title="Couldn’t send code"
          tone="destructive"
        />
      ) : null}
    </div>
  )
}

/** jo***@gmail.com, as in the Figma resend dialog. */
function maskEmail(email: string): string {
  const [user, domain] = email.split('@')
  if (!domain) return email
  return `${user.slice(0, 2)}***@${domain}`
}

/**
 * Six joined boxes over one hidden input, so paste, autofill of the e-mailed
 * code and backspace all work like a normal field.
 */
function OtpInput({
  error,
  onChange,
  value,
}: {
  error: boolean
  onChange: (value: string) => void
  value: string
}) {
  const [focused, setFocused] = useState(false)
  return (
    <label
      className={clsx(
        'relative flex w-full max-w-[375px] cursor-text overflow-hidden rounded-[10px]',
        error && 'shake',
      )}
    >
      <span className="sr-only">Verification code</span>
      <input
        autoComplete="one-time-code"
        autoFocus
        className="absolute inset-0 opacity-0"
        inputMode="numeric"
        maxLength={6}
        onBlur={() => setFocused(false)}
        onChange={(e) => onChange(e.target.value.replace(/\D/g, '').slice(0, 6))}
        onFocus={() => setFocused(true)}
        pattern="[0-9]*"
        value={value}
      />
      {Array.from({ length: 6 }, (_, i) => {
        const active = focused && i === Math.min(value.length, 5)
        return (
          <span
            aria-hidden
            className={clsx(
              'bg-input text-primary -mr-[1.5px] flex h-[63px] flex-1 items-center justify-center border-[1.5px] text-[22px] transition-colors first:rounded-l-[10px] last:mr-0 last:rounded-r-[10px]',
              error
                ? 'border-destructive'
                : active
                  ? 'border-primary relative z-10'
                  : 'border-border',
            )}
            key={i}
          >
            {value[i] ?? (active ? <span className="bg-primary h-6 w-px animate-pulse" /> : '')}
          </span>
        )
      })}
    </label>
  )
}
