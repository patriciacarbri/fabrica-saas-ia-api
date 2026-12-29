import { ErrorMessage } from '../../../components/ErrorMessage'
import { Field } from '../../../components/Field'
import { Form } from '../../../components/Form'
import { RoleSelect } from '../../../components/RoleSelect'
import { useSession } from '../../../contexts/SessionContext'
import { useAction } from '../../../hooks/useAction'
import { useData } from '../../../hooks/useData'
import { api, unwrap, type Role } from '../../../services/api'
import { assignableRoles, ROLE_LABELS } from '../../../shared/roles'
import { formatDate } from '../../../utils/formatDate'

const loadInvitations = () => unwrap(api.GET('/api/v1/invitations'))

export function InvitationPanel() {
  const { activeOrganization } = useSession()
  const { data: invitations, error: loadError, reload } = useData(loadInvitations)
  const { pending, error, run } = useAction()

  async function revoke(id: string) {
    const params = { path: { invitation_id: id } }
    await unwrap(api.DELETE('/api/v1/invitations/{invitation_id}', { params }))
    await reload()
  }

  return (
    <section>
      <h2>Convidar</h2>
      <Form
        inline
        submitLabel="Enviar convite"
        onSubmit={async ({ email = '', role }, form) => {
          await unwrap(api.POST('/api/v1/invitations', { body: { email, role: role as Role } }))
          form.reset()
          await reload()
        }}
      >
        <Field label="E-mail" name="email" type="email" autoComplete="off" />
        <div className="field">
          <label htmlFor="invitation-role">Papel</label>
          <RoleSelect
            id="invitation-role"
            name="role"
            roles={assignableRoles(activeOrganization?.role)}
          />
        </div>
      </Form>

      <h2>Convites pendentes</h2>
      <ErrorMessage>{error ?? loadError}</ErrorMessage>
      {invitations?.length === 0 && <p className="muted">Nenhum convite pendente.</p>}
      <ul className="choices">
        {invitations?.map(({ id, email, role, expires_at }) => (
          <li key={id}>
            {email} ({ROLE_LABELS[role]}), vale até {formatDate(expires_at)}{' '}
            <button
              type="button"
              aria-label={`Cancelar convite de ${email}`}
              disabled={pending}
              onClick={() => void run(() => revoke(id))}
            >
              Cancelar
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
