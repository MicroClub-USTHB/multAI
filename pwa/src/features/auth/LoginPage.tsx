import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate, useSearch } from '@tanstack/react-router'
import { ArrowRight } from 'lucide-react'
import { type FormEvent, useState } from 'react'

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

  return (
    <AuthShell>
      <AuthHeading subtitle="Use your MultiAI account to find your event photos." title="Sign in" />

      <div className="mt-7">
        {mcidError ? <ErrorAlert className="mb-4">{mcidError}</ErrorAlert> : null}
        <McidButton />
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
            autoComplete="current-password"
            enterKeyHint="go"
            error={errors.password}
            id="password"
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Your password"
            value={password}
          />
        </div>

        {mutation.isError ? <ErrorAlert>{mutation.error.message}</ErrorAlert> : null}

        <CtaButton
          className="mt-2"
          icon={ArrowRight}
          label="Sign in"
          loading={mutation.isPending}
          type="submit"
        />
      </form>

      <AuthFootnote>
        New to MultiAI?{' '}
        <Link className="font-semibold text-[#00012C] underline-offset-4" to="/register">
          Create an account
        </Link>
      </AuthFootnote>
    </AuthShell>
  )
}
