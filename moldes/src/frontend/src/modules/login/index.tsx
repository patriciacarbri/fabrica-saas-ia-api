import { Link, useLocation, useNavigate, useSearchParams } from 'react-router'

import { Field } from '../../components/Field'
import { Form } from '../../components/Form'
import { useSession } from '../../contexts/SessionContext'
import { CenteredLayout } from '../../layout/CenteredLayout'
import { login } from '../../services/auth'
import { safePath } from '../../utils/safePath'

export function LoginModule() {
  const { refresh } = useSession()
  const { search } = useLocation()
  const [params] = useSearchParams()
  const navigate = useNavigate()

  async function submit({ email = '', password = '' }: Record<string, string>) {
    if ((await login(email, password)) === 'email_not_verified') {
      await navigate({ pathname: '/confirmar-email', search })
      return
    }
    await refresh()
    const next = safePath(params.get('next'))
    // The admin panel is served by Django, outside this application.
    if (next.startsWith('/admin')) window.location.assign(next)
    else await navigate(next, { replace: true })
  }

  return (
    <CenteredLayout title="Entrar">
      <Form submitLabel="Entrar" onSubmit={submit}>
        <Field label="E-mail" name="email" type="email" autoComplete="username" />
        <Field label="Senha" name="password" type="password" autoComplete="current-password" />
      </Form>
      <p>
        <Link to="/recuperar-senha">Esqueci a senha</Link>
      </p>
      <p>
        Ainda não tem conta? <Link to={{ pathname: '/criar-conta', search }}>Criar conta</Link>
      </p>
    </CenteredLayout>
  )
}
