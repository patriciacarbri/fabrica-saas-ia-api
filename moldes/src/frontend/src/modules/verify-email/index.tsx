import { Link, useLocation, useNavigate, useSearchParams } from 'react-router'

import { Field } from '../../components/Field'
import { Form } from '../../components/Form'
import { useSession } from '../../contexts/SessionContext'
import { CenteredLayout } from '../../layout/CenteredLayout'
import { verifyEmail } from '../../services/auth'
import { safePath } from '../../utils/safePath'

export function VerifyEmailModule() {
  const { refresh } = useSession()
  const { search } = useLocation()
  const [params] = useSearchParams()
  const navigate = useNavigate()

  return (
    <CenteredLayout title="Confirme seu e-mail">
      <p>Enviamos um código para o seu e-mail. Digite-o abaixo para continuar.</p>
      <Form
        submitLabel="Confirmar"
        onSubmit={async ({ code = '' }) => {
          const authenticated = await verifyEmail(code.trim())
          await refresh()
          await navigate(
            authenticated ? safePath(params.get('next')) : { pathname: '/entrar', search },
            { replace: true },
          )
        }}
      >
        <Field label="Código" name="code" autoComplete="one-time-code" />
      </Form>
      <p>
        Não recebeu? Confira o spam ou <Link to={{ pathname: '/entrar', search }}>entre de novo</Link>{' '}
        para receber outro.
      </p>
    </CenteredLayout>
  )
}
