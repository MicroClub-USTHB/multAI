import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { ArrowRight, Check } from 'lucide-react'
import { type FormEvent, useEffect, useState } from 'react'

import { CtaButton, ErrorAlert, FieldLabel, PasswordInput, TextInput } from '../../components/ui'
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

  const finish = useMutation({
    mutationFn: fetchMe,
    onSuccess: async (me, _vars, _ctx, { client }) => {
      client.setQueryData(meKey, me)
      await signedIn()
      await navigate({ replace: true, to: me.user.is_onboarded ? '/' : '/enroll' })
    },
  })

  return (
    <AuthShell>
      {pending ? (
        <OtpStep
          credentials={pending}
          onBack={() => setPending(null)}
          onVerified={() => finish.mutate()}
        />
      ) : (
        <RegisterForm onOtpSent={setPending} onSignedIn={() => finish.mutate()} />
      )}
      {finish.isError ? <ErrorAlert className="mt-4">{finish.error.message}</ErrorAlert> : null}
    </AuthShell>
  )
}

type FormErrors = { confirm?: null | string; email?: null | string; password?: null | string }

function RegisterForm({
  onOtpSent,
  onSignedIn,
}: {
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
      password: validateNewPassword(password),
    }
    setErrors(next)
    if (next.email || next.password || next.confirm) return
    mutation.mutate({ email: email.trim(), password })
  }

  return (
    <>
      <AuthHeading
        subtitle="Join Micro Club and get every photo you're in."
        title="Create account"
      />

      <div className="mt-7">
        <McidButton label="Sign up with MCID" />
        <p className="text-muted-foreground mt-2 text-center text-xs">
          Micro Club member? No account needed.
        </p>
      </div>
      <OrDivider />

      <form className="space-y-4" noValidate onSubmit={submit}>
        <div>
          <FieldLabel htmlFor="email">Email</FieldLabel>
          <TextInput
            autoCapitalize="none"
            autoComplete="email"
            autoCorrect="off"
            enterKeyHint="next"
            error={errors.email}
            id="email"
            inputMode="email"
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            spellCheck={false}
            type="email"
            value={email}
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
            placeholder="At least 8 characters"
            value={password}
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
            placeholder="Type it again"
            value={confirm}
          />
        </div>

        {mutation.isError ? <ErrorAlert>{mutation.error.message}</ErrorAlert> : null}

        <CtaButton
          className="mt-2"
          icon={ArrowRight}
          label="Continue"
          loading={mutation.isPending}
          type="submit"
        />
      </form>

      <AuthFootnote>
        Already have an account?{' '}
        <Link className="font-semibold text-[#00012C] underline-offset-4" to="/login">
          Sign in
        </Link>
      </AuthFootnote>
    </>
  )
}

const STRENGTH = [
  { bar: 'bg-destructive', label: 'Weak' },
  { bar: 'bg-warning', label: 'Fair' },
  { bar: 'bg-indigo', label: 'Good' },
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
              i < filled ? level.bar : 'bg-[#00012C]/10',
            )}
            key={i}
          />
        ))}
      </div>
      <span className="w-12 text-right text-xs font-medium text-[#00012C]/60">{level.label}</span>
    </div>
  )
}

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
    onSuccess: () => {
      verify.reset()
      setCountdown(RESEND_COOLDOWN_S)
    },
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (otp.length === 6) verify.mutate(otp)
  }

  const error = verify.error ?? resend.error

  return (
    <>
      <AuthHeading
        subtitle={
          <>
            We sent a 6-digit code to{' '}
            <span className="font-semibold break-all text-[#00012C]">{credentials.email}</span>.
          </>
        }
        title="Check your email"
      />

      <form className="mt-7 space-y-4" noValidate onSubmit={submit}>
        <div>
          <FieldLabel htmlFor="otp">Verification code</FieldLabel>
          <input
            autoComplete="one-time-code"
            autoFocus
            className="bg-card border-input focus-visible:border-ring focus-visible:ring-ring/50 h-14 w-full rounded-xl border pl-[0.5em] text-center text-2xl font-semibold tracking-[0.5em] shadow-xs outline-none placeholder:text-[#00012C]/20 focus-visible:ring-3"
            id="otp"
            inputMode="numeric"
            maxLength={6}
            onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
            pattern="[0-9]*"
            placeholder="000000"
            value={otp}
          />
        </div>

        {error ? <ErrorAlert>{error.message}</ErrorAlert> : null}

        <CtaButton
          className="mt-2"
          disabled={otp.length !== 6}
          icon={Check}
          label="Verify"
          loading={verify.isPending}
          type="submit"
        />

        <button
          className="w-full py-1 text-sm font-medium text-[#00012C]/70 disabled:text-[#00012C]/40"
          disabled={countdown > 0 || resend.isPending}
          onClick={() => resend.mutate()}
          type="button"
        >
          {countdown > 0 ? `Resend code in ${countdown}s` : 'Resend code'}
        </button>
      </form>

      <AuthFootnote>
        Wrong email?{' '}
        <button className="font-semibold text-[#00012C]" onClick={onBack} type="button">
          Go back
        </button>
      </AuthFootnote>
    </>
  )
}
