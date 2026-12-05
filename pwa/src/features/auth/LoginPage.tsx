import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { type FormEvent, useState } from 'react'

import { Button, ErrorNotice, TextField } from '../../components/ui'
import { login } from './api'
import { AuthLayout } from './AuthLayout'
import { useSession } from './session'

export function LoginPage() {
  const navigate = useNavigate()
  const { signedIn } = useSession()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  const mutation = useMutation({
    mutationFn: login,
    onSuccess: async () => {
      await signedIn()
      await navigate({ to: '/' })
    },
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    mutation.mutate({ email: email.trim(), password })
  }

  return (
    <AuthLayout subtitle="Retrouve tes photos des événements Micro Club." title="Connexion">
      <form className="flex flex-col gap-4" onSubmit={submit}>
        <TextField
          autoComplete="email"
          inputMode="email"
          label="E-mail"
          name="email"
          onChange={(e) => setEmail(e.target.value)}
          required
          type="email"
          value={email}
        />
        <TextField
          autoComplete="current-password"
          label="Mot de passe"
          name="password"
          onChange={(e) => setPassword(e.target.value)}
          required
          type="password"
          value={password}
        />
        <ErrorNotice message={mutation.error?.message} />
        <Button className="mt-2" loading={mutation.isPending} type="submit">
          Se connecter
        </Button>
      </form>
      <p className="text-muted mt-8 text-center text-sm">
        Pas encore de compte ?{' '}
        <Link className="text-brand font-semibold" to="/register">
          Créer un compte
        </Link>
      </p>
    </AuthLayout>
  )
}
