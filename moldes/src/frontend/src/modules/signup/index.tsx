import { Link, useLocation, useNavigate } from 'react-router'

import { Field } from '../../components/Field'
import { Form } from '../../components/Form'
import { CenteredLayout } from '../../layout/CenteredLayout'
import { signUp } from '../../services/auth'
import { PASSWORD_HINT } from '../../shared/password'

export function SignupModule() {
  const { search } = useLocation()
  const navigate = useNavigate()

  return (
    <CenteredLayout title="Criar conta">
      <Form
        submitLabel="Criar conta"
        onSubmit={async ({ email = '', password = '' }) => {
          await signUp(email, password)
          await navigate({ pathname: '/confirmar-email', search })
        }}
      >
        <Field label="E-mail" name="email" type="email" autoComplete="username" />
        <Field
          label="Senha"
          name="password"
          type="password"
          autoComplete="new-password"
          hint={PASSWORD_HINT}
        />
      </Form>
      <p>
        Já tem conta? <Link to={{ pathname: '/entrar', search }}>Entrar</Link>
      </p>
    </CenteredLayout>
  )
}
