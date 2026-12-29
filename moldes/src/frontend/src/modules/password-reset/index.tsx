import { useState } from 'react'
import { Link, useNavigate } from 'react-router'

import { Field } from '../../components/Field'
import { Form } from '../../components/Form'
import { CenteredLayout } from '../../layout/CenteredLayout'
import { requestPasswordReset, resetPassword } from '../../services/auth'
import { PASSWORD_HINT } from '../../shared/password'

export function PasswordResetModule() {
  const [requested, setRequested] = useState(false)
  const navigate = useNavigate()

  return (
    <CenteredLayout title="Recuperar senha">
      {requested ? (
        <>
          <p>Se houver uma conta com esse e-mail, enviamos um código para ele.</p>
          <Form
            key="reset"
            submitLabel="Trocar senha"
            onSubmit={async ({ code = '', password = '' }) => {
              await resetPassword(code.trim(), password)
              await navigate('/entrar', { replace: true })
            }}
          >
            <Field label="Código" name="code" autoComplete="one-time-code" />
            <Field
              label="Nova senha"
              name="password"
              type="password"
              autoComplete="new-password"
              hint={PASSWORD_HINT}
            />
          </Form>
          <p>
            <button type="button" onClick={() => setRequested(false)}>
              Pedir outro código
            </button>
          </p>
        </>
      ) : (
        <Form
          key="request"
          submitLabel="Enviar código"
          onSubmit={async ({ email = '' }) => {
            await requestPasswordReset(email)
            setRequested(true)
          }}
        >
          <Field label="E-mail" name="email" type="email" autoComplete="username" />
        </Form>
      )}
      <p>
        <Link to="/entrar">Voltar para entrar</Link>
      </p>
    </CenteredLayout>
  )
}
