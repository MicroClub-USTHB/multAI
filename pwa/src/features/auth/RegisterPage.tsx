import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { type FormEvent, useEffect, useState } from 'react'

import { useSnackbar } from '../../components/snackbar'
import {
  AccentBar,
  ElevatedButton,
  FieldLabel,
  PasswordInput,
  TextInput,
} from '../../components/ui'
import { randomOnboardingImage } from '../../lib/images'
import { H_PAD, hc, vh } from '../../lib/layout'
import { type Credentials, fetchMe, meKey, register, resendOtp, verifyRegistration } from './api'
import { PhotoComposition, REGISTER_COMPOSITION } from './PhotoComposition'
import { useSession } from './session'
import {
  passwordStrength,
  validateConfirmPassword,
  validateEmail,
  validateNewPassword,
} from './validators'

const RESEND_COOLDOWN_S = 60

/** Port of features/auth/presentation/screens/register/register_page.dart. */
export function RegisterPage() {
  const navigate = useNavigate()
  const snackbar = useSnackbar()
  const { signedIn } = useSession()
  const [image] = useState(randomOnboardingImage)
  const [pending, setPending] = useState<Credentials | null>(null)

  const finish = useMutation({
    mutationFn: fetchMe,
    onError: (error) => snackbar.showError(error.message),
    onSuccess: async (me, _vars, _ctx, { client }) => {
      client.setQueryData(meKey, me)
      await signedIn()
      await navigate({ replace: true, to: me.user.is_onboarded ? '/' : '/enroll' })
    },
  })

  const isOtpStep = pending !== null

  return (
    <div className="bg-background pt-safe pb-safe flex min-h-dvh flex-col overflow-x-hidden">
      <div className="flex-1">
        <PhotoComposition
          height={vh(isOtpStep ? 0.34 : 0.28)}
          image={image}
          {...REGISTER_COMPOSITION}
        />
        {pending ? (
          <OtpStep credentials={pending} onVerified={() => finish.mutate()} />
        ) : (
          <RegisterForm onOtpSent={setPending} onSignedIn={() => finish.mutate()} />
        )}
      </div>

      <p className="t-body-small text-secondary-text text-center" style={{ paddingBlock: hc(16) }}>
        {isOtpStep ? 'Wrong email? ' : 'Already have an account? '}
        {isOtpStep ? (
          <button
            className="text-primary-accent font-semibold"
            onClick={() => setPending(null)}
            type="button"
          >
            Go back
          </button>
        ) : (
          <Link className="text-primary-accent font-semibold" to="/login">
            Sign In
          </Link>
        )}
      </p>
    </div>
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
  const snackbar = useSnackbar()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState<FormErrors>({})

  const mutation = useMutation({
    mutationFn: (credentials: Credentials) => register(credentials),
    onError: (error) => snackbar.showError(error.message),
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
    ;(document.activeElement as HTMLElement | null)?.blur()
    mutation.mutate({ email: email.trim(), password })
  }

  return (
    <form noValidate onSubmit={submit} style={{ padding: `${hc(24)} ${H_PAD} 0` }}>
      <AccentBar />
      <div className="h-4" />
      <h1 className="t-display-small text-primary-text leading-[1.1]">Create account.</h1>
      <p className="t-body-medium text-secondary-text mt-1.5 text-[15px]">
        Join Micro Club. Your moments await.
      </p>
      <div className="h-8" />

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
        placeholder="name@example.com"
        spellCheck={false}
        type="email"
        value={email}
      />
      <div className="h-[18px]" />

      <FieldLabel htmlFor="password">Password</FieldLabel>
      <PasswordInput
        autoComplete="new-password"
        enterKeyHint="next"
        error={errors.password}
        id="password"
        onChange={(e) => setPassword(e.target.value)}
        value={password}
      />
      <div className="h-2" />
      <PasswordStrength value={password} />
      <div className="h-2.5" />

      <FieldLabel htmlFor="confirm">Confirm Password</FieldLabel>
      <PasswordInput
        autoComplete="new-password"
        enterKeyHint="done"
        error={errors.confirm}
        id="confirm"
        onChange={(e) => setConfirm(e.target.value)}
        value={confirm}
      />
      <div className="h-8" />

      <ElevatedButton
        icon="arrowForwardRounded"
        label="Continue"
        loading={mutation.isPending}
        type="submit"
      />
      <div className="h-6" />
    </form>
  )
}

const STRENGTH_COLORS = ['bg-error', 'bg-warning', 'bg-primary-accent', 'bg-success']

/** _PasswordStrengthIndicator: 4 bars of 3px, coloured by the number of rules met. */
function PasswordStrength({ value }: { value: string }) {
  const strength = passwordStrength(value)
  const segments = strength === 0 ? 1 : Math.min(strength, 4)
  const active = strength === 0 ? 'bg-neutral-300/30' : STRENGTH_COLORS[Math.min(strength - 1, 3)]
  return (
    <div aria-hidden className="flex gap-1">
      {[0, 1, 2, 3].map((i) => (
        <div
          className={clsx(
            'h-[3px] flex-1 rounded-[1.5px] transition-colors',
            i < segments ? active : 'bg-neutral-300/15',
          )}
          key={i}
        />
      ))}
    </div>
  )
}

function OtpStep({
  credentials,
  onVerified,
}: {
  credentials: Credentials
  onVerified: () => void
}) {
  const snackbar = useSnackbar()
  const [otp, setOtp] = useState('')
  const [countdown, setCountdown] = useState(RESEND_COOLDOWN_S)

  useEffect(() => {
    if (countdown <= 0) return
    const id = setTimeout(() => setCountdown((s) => s - 1), 1000)
    return () => clearTimeout(id)
  }, [countdown])

  const verify = useMutation({
    mutationFn: (code: string) => verifyRegistration(credentials, code),
    onError: (error) => snackbar.showError(error.message),
    onSuccess: onVerified,
  })

  const resend = useMutation({
    mutationFn: () => resendOtp(credentials.email),
    onError: () => snackbar.showError('Failed to resend OTP. Please try again.'),
    onSuccess: () => setCountdown(RESEND_COOLDOWN_S),
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (otp.length !== 6) return
    ;(document.activeElement as HTMLElement | null)?.blur()
    verify.mutate(otp)
  }

  const busy = verify.isPending || resend.isPending

  return (
    <form noValidate onSubmit={submit} style={{ padding: `${hc(28)} ${H_PAD} 0` }}>
      <AccentBar />
      <div className="h-4" />
      <h1 className="t-display-small text-primary-text leading-[1.1]">Check your email.</h1>
      <p className="t-body-medium text-secondary-text mt-1.5 text-[15px]">
        We sent a 6-digit code to{' '}
        <span className="text-primary-accent font-semibold">{credentials.email}</span>
      </p>
      <div className="h-10" />

      <input
        aria-label="Verification code"
        autoComplete="one-time-code"
        autoFocus
        className={clsx(
          't-display-medium bg-input-fill text-primary-text border-input-border focus:border-primary-accent h-[66px] w-full rounded-md border text-center tracking-[14px] outline-none focus:border-[1.5px]',
          'pl-[14px] placeholder:text-neutral-300/30',
        )}
        inputMode="numeric"
        maxLength={6}
        onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
        pattern="[0-9]*"
        placeholder="------"
        value={otp}
      />
      <div className="h-8" />

      <ElevatedButton icon="checkRounded" label="Verify" loading={verify.isPending} type="submit" />
      <div className="h-4" />

      <div className="flex justify-center">
        <button
          className="t-body-small text-primary-accent px-3 py-2 font-semibold"
          disabled={busy || countdown > 0}
          onClick={() => resend.mutate()}
          type="button"
        >
          {countdown > 0 ? `Resend code (${countdown}s)` : 'Resend code'}
        </button>
      </div>
      <div className="h-6" />
    </form>
  )
}
