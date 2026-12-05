import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { type FormEvent, useState } from 'react'

import { useSnackbar } from '../../components/snackbar'
import {
  AccentBar,
  ElevatedButton,
  FieldLabel,
  PasswordInput,
  TextInput,
} from '../../components/ui'
import { randomOnboardingImage } from '../../lib/images'
import { H_PAD, hc, SECTION_SPACING, vh } from '../../lib/layout'
import { fetchMe, login, meKey } from './api'
import { LOGIN_COMPOSITION, PhotoComposition } from './PhotoComposition'
import { useSession } from './session'
import { validateEmail, validateLoginPassword } from './validators'

/** Port of features/auth/presentation/screens/login/login_page.dart. */
export function LoginPage() {
  const navigate = useNavigate()
  const snackbar = useSnackbar()
  const { signedIn } = useSession()
  const [image] = useState(randomOnboardingImage)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<{ email?: null | string; password?: null | string }>({})

  const mutation = useMutation({
    mutationFn: async () => {
      await login({ email: email.trim(), password })
      return fetchMe()
    },
    onError: (error) => snackbar.showError(error.message),
    onSuccess: async (me, _vars, _ctx, { client }) => {
      client.setQueryData(meKey, me)
      await signedIn()
      await navigate({ replace: true, to: me.user.is_onboarded ? '/' : '/enroll' })
    },
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const next = { email: validateEmail(email), password: validateLoginPassword(password) }
    setErrors(next)
    if (next.email || next.password) return
    ;(document.activeElement as HTMLElement | null)?.blur()
    mutation.mutate()
  }

  return (
    <div className="bg-background pt-safe pb-safe flex min-h-dvh flex-col overflow-x-hidden">
      <form className="flex-1" noValidate onSubmit={submit}>
        <PhotoComposition height={vh(0.35)} image={image} {...LOGIN_COMPOSITION} />
        <div style={{ padding: `${hc(28)} ${H_PAD} 0` }}>
          <AccentBar />
          <div style={{ height: SECTION_SPACING }} />
          <h1 className="t-display-small text-primary-text leading-[1.1]">Welcome back.</h1>
          <p className="t-body-medium text-secondary-text text-[15px]" style={{ marginTop: hc(6) }}>
            Sign in to your account.
          </p>
          <div style={{ height: hc(36) }} />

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
          <div style={{ height: SECTION_SPACING }} />

          <FieldLabel htmlFor="password">Password</FieldLabel>
          <PasswordInput
            autoComplete="current-password"
            enterKeyHint="done"
            error={errors.password}
            id="password"
            onChange={(e) => setPassword(e.target.value)}
            value={password}
          />
          <div style={{ height: hc(32) }} />

          <ElevatedButton
            icon="arrowForwardRounded"
            label="Sign In"
            loading={mutation.isPending}
            type="submit"
          />
          <div style={{ height: SECTION_SPACING }} />
        </div>
      </form>

      <p className="t-body-small text-secondary-text text-center" style={{ paddingBlock: hc(16) }}>
        Don&apos;t have an account?{' '}
        <Link className="text-primary-accent font-semibold" to="/register">
          Sign Up
        </Link>
      </p>
    </div>
  )
}
