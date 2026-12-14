import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate, useSearch } from '@tanstack/react-router'
import { Mail } from 'lucide-react'
import { type FormEvent, useState } from 'react'

import type { MascotMood } from '../../components/brand/Mascot'

import { CtaButton, ErrorAlert, FieldLabel, PasswordInput, TextInput } from '../../components/ui'
import { fetchMe, login, meKey } from './api'
import { AuthFootnote, AuthHeading, AuthShell } from './AuthShell'
import { mcidErrorMessage } from './mcid'
import { McidButton, OrDivider } from './McidButton'
import { useSession } from './session'
import { validateEmail, validateLoginPassword } from './validators'

export function LoginPage() {
  const navigate = useNavigate()
  const { signedIn } = useSession()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<{ email?: null | string; password?: null | string }>({})
  const [focus, setFocus] = useState<'email' | 'password' | null>(null)
  const mcidError = mcidErrorMessage(useSearch({ strict: false }).mcid_error)

  const mutation = useMutation({
    mutationFn: async () => {
      await login({ email: email.trim(), password })
      return fetchMe()
    },
    onSuccess: async (me, _vars, _ctx, { client }) => {
      client.setQueryData(meKey, me)
      await signedIn()
      await navigate({ replace: true, to: me.user.is_onboarded ? '/' : '/enroll' })
    },
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const next = { email: validateEmail(email.trim()), password: validateLoginPassword(password) }
    setErrors(next)
    if (next.email || next.password) return
    mutation.mutate()
  }

  // The mascot looks down at the e-mail, away from the password, and is sad on an error.
  const hasError = mutation.isError || Boolean(errors.email || errors.password)
  const mood: MascotMood =
    focus === 'password' ? 'up' : focus === 'email' ? 'down' : hasError ? 'sad' : 'idle'

  return (
    <AuthShell mood={mood}>
      <div className="stagger">
        <AuthHeading subtitle="Your memories are just a click away" title="Welcome Back" />

        {mcidError ? <ErrorAlert className="mb-4">{mcidError}</ErrorAlert> : null}

        <form className="space-y-4" noValidate onSubmit={submit}>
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
              onBlur={() => setFocus(null)}
              onFocus={() => setFocus('email')}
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
              autoComplete="current-password"
              enterKeyHint="go"
              error={errors.password}
              id="password"
              onBlur={() => setFocus(null)}
              onChange={(e) => setPassword(e.target.value)}
              onFocus={() => setFocus('password')}
              placeholder="enter your password"
              value={password}
            />
          </div>

          {mutation.isError ? <ErrorAlert>{mutation.error.message}</ErrorAlert> : null}

          <CtaButton className="!mt-9" label="Log in" loading={mutation.isPending} type="submit" />
        </form>

        <AuthFootnote>
          Don’t have an account?{' '}
          <Link className="text-accent-foreground font-medium hover:underline" to="/register">
            Sign Up
          </Link>
        </AuthFootnote>

        {/* Not in Figma: the club's single sign-on stays available. */}
        <OrDivider />
        <McidButton />
      </div>
    </AuthShell>
  )
}
