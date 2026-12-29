import { useNavigate } from 'react-router'

import { ErrorMessage } from '../../components/ErrorMessage'
import { Field } from '../../components/Field'
import { Form } from '../../components/Form'
import { useSession } from '../../contexts/SessionContext'
import { useAction } from '../../hooks/useAction'
import { CenteredLayout } from '../../layout/CenteredLayout'
import { api, unwrap } from '../../services/api'
import { ROLE_LABELS } from '../../shared/roles'

export function OrganizationsModule() {
  const { profile, refresh } = useSession()
  const { pending, error, run } = useAction()
  const navigate = useNavigate()
  const organizations = profile?.organizations ?? []

  async function enter() {
    await refresh()
    await navigate('/')
  }

  return (
    <CenteredLayout title={organizations.length ? 'Escolha a organização' : 'Crie sua organização'}>
      {organizations.length > 0 && (
        <ul className="choices">
          {organizations.map(({ id, name, role }) => (
            <li key={id}>
              <button
                type="button"
                disabled={pending}
                onClick={() =>
                  void run(async () => {
                    await unwrap(
                      api.POST('/api/v1/organizations/{organization_id}/activate', {
                        params: { path: { organization_id: id } },
                      }),
                    )
                    await enter()
                  })
                }
              >
                {name} <span className="muted">({ROLE_LABELS[role]})</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <ErrorMessage>{error}</ErrorMessage>
      {organizations.length > 0 && <h2>Nova organização</h2>}
      <Form
        submitLabel="Criar organização"
        onSubmit={async ({ name = '' }) => {
          await unwrap(api.POST('/api/v1/organizations', { body: { name } }))
          await enter()
        }}
      >
        <Field label="Nome" name="name" maxLength={120} autoComplete="organization" />
      </Form>
    </CenteredLayout>
  )
}
