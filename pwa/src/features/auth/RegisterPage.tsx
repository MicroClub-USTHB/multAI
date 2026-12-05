import { useMutation } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { type FormEvent, useState } from 'react'

import { Button, ErrorNotice, TextField } from '../../components/ui'
import { register, resendOtp, verifyRegistration } from './api'
import { AuthLayout } from './AuthLayout'
import { passwordProblems } from './password'
import { useSession } from './session'

export function RegisterPage() {
  const navigate = useNavigate()
  const { signedIn } = useSession()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [otp, setOtp] = useState('')
  const [otpEmail, setOtpEmail] = useState<null | string>(null)
  const [localError, setLocalError] = useState<null | string>(null)

  const finish = async () => {
    await signedIn()
    await navigate({ to: '/enroll' })
  }

  const registerMutation = useMutation({
    mutationFn: register,
    onSuccess: async (result) => {
      if (result.kind === 'otp') setOtpEmail(result.email)
      else await finish()
    },
  })

  const verifyMutation = useMutation({
    mutationFn: () => verifyRegistration({ email: email.trim(), password }, otp),
    onSuccess: finish,
  })

  const resendMutation = useMutation({ mutationFn: () => resendOtp(email.trim()) })

  const submitRegister = (event: FormEvent) => {
    event.preventDefault()
    const problems = passwordProblems(password)
    if (problems.length > 0) {
      setLocalError(`Le mot de passe doit contenir : ${problems.join(', ')}.`)
      return
    }
    if (password !== confirm) {
      setLocalError('Les deux mots de passe ne correspondent pas.')
      return
    }
    setLocalError(null)
    registerMutation.mutate({ email: email.trim(), password })
  }

  const submitOtp = (event: FormEvent) => {
    event.preventDefault()
    verifyMutation.mutate()
  }

  if (otpEmail) {
    return (
      <AuthLayout
        subtitle={`Saisis le code à 6 chiffres envoyé à ${otpEmail}.`}
        title="Vérifie ton e-mail"
      >
        <form className="flex flex-col gap-4" onSubmit={submitOtp}>
          <TextField
            autoComplete="one-time-code"
            inputMode="numeric"
            label="Code"
            maxLength={6}
            minLength={6}
            name="otp"
            onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))}
            pattern="\d{6}"
            required
            value={otp}
          />
          <ErrorNotice message={verifyMutation.error?.message ?? resendMutation.error?.message} />
          {resendMutation.isSuccess ? (
            <p className="text-success text-sm">Un nouveau code a été envoyé.</p>
          ) : null}
          <Button className="mt-2" loading={verifyMutation.isPending} type="submit">
            Valider
          </Button>
          <Button
            loading={resendMutation.isPending}
            onClick={() => resendMutation.mutate()}
            variant="ghost"
          >
            Renvoyer le code
          </Button>
        </form>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      subtitle="Un compte pour recevoir tes photos des événements."
      title="Créer un compte"
    >
      <form className="flex flex-col gap-4" onSubmit={submitRegister}>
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
          autoComplete="new-password"
          label="Mot de passe"
          name="password"
          onChange={(e) => setPassword(e.target.value)}
          required
          type="password"
          value={password}
        />
        <TextField
          autoComplete="new-password"
          label="Confirme le mot de passe"
          name="confirm"
          onChange={(e) => setConfirm(e.target.value)}
          required
          type="password"
          value={confirm}
        />
        <p className="text-muted text-xs">
          8 caractères minimum, avec une majuscule, une minuscule, un chiffre et un caractère
          spécial.
        </p>
        <ErrorNotice message={localError ?? registerMutation.error?.message} />
        <Button className="mt-2" loading={registerMutation.isPending} type="submit">
          Continuer
        </Button>
      </form>
      <p className="text-muted mt-8 text-center text-sm">
        Déjà inscrit ?{' '}
        <Link className="text-brand font-semibold" to="/login">
          Se connecter
        </Link>
      </p>
    </AuthLayout>
  )
}
