import { useState } from 'react'
import { Link, useNavigate } from 'react-router'

import { ErrorMessage } from '../../components/ErrorMessage'
import { LoadFailure } from '../../components/LoadFailure'
import { useSession } from '../../contexts/SessionContext'
import { useAction } from '../../hooks/useAction'
import { CenteredLayout } from '../../layout/CenteredLayout'
import { api, unwrap } from '../../services/api'
import { forgetInvitationToken, readInvitationToken } from './service/pendingInvitation'

export function InvitationModule() {
  const [token] = useState(readInvitationToken)
  const { profile, failed, refresh } = useSession()
  const { pending, error, run } = useAction()
  const navigate = useNavigate()

  async function accept(invitation: string) {
    await unwrap(api.POST('/api/v1/invitations/accept', { body: { token: invitation } }))
    forgetInvitationToken()
    await refresh()
    await navigate('/', { replace: true })
  }

  return (
    <CenteredLayout title="Convite">
      {!token && <p>Este link está incompleto. Abra o convite pelo e-mail que você recebeu.</p>}
      {failed && <LoadFailure />}
      {token && profile === null && (
        <>
          <p>Para aceitar, use o mesmo e-mail que recebeu o convite.</p>
          <p>
            <Link to="/entrar?next=/convite">Entrar</Link> ou{' '}
            <Link to="/criar-conta?next=/convite">criar conta</Link>
          </p>
        </>
      )}
      {token && profile && (
        <>
          <p>Você está usando a conta {profile.email}.</p>
          <button type="button" disabled={pending} onClick={() => void run(() => accept(token))}>
            Aceitar convite
          </button>
          <ErrorMessage>{error}</ErrorMessage>
        </>
      )}
    </CenteredLayout>
  )
}
