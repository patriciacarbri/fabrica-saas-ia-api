import { ErrorMessage } from '../../../components/ErrorMessage'
import { RoleSelect } from '../../../components/RoleSelect'
import { useSession } from '../../../contexts/SessionContext'
import { useAction } from '../../../hooks/useAction'
import { useData } from '../../../hooks/useData'
import { api, unwrap, type Member, type Role } from '../../../services/api'
import { assignableRoles, canManage, ROLE_LABELS } from '../../../shared/roles'

const loadMembers = () => unwrap(api.GET('/api/v1/members'))

export function MemberList() {
  const { profile, activeOrganization, refresh } = useSession()
  const { data: members, error: loadError, reload } = useData(loadMembers)
  const { pending, error, run } = useAction()
  const myRole = activeOrganization?.role
  const roles = assignableRoles(myRole)

  /** Changing yourself changes what you may see, so the session is refreshed too. */
  async function update(member: Member) {
    if (member.user_id === profile?.id) await refresh()
    await reload()
  }

  async function changeRole(member: Member, role: Role) {
    const params = { path: { member_id: member.id } }
    await unwrap(api.PATCH('/api/v1/members/{member_id}', { params, body: { role } }))
    await update(member)
  }

  async function remove(member: Member) {
    if (!window.confirm(`Remover ${member.email} da organização?`)) return
    const params = { path: { member_id: member.id } }
    await unwrap(api.DELETE('/api/v1/members/{member_id}', { params }))
    await update(member)
  }

  return (
    <>
      <ErrorMessage>{error ?? loadError}</ErrorMessage>
      <div className="table">
        <table>
          <thead>
            <tr>
              <th>E-mail</th>
              <th>Papel</th>
              <th>Ações</th>
            </tr>
          </thead>
          <tbody>
            {members?.map((member) => {
              const editable = canManage(myRole) && roles.includes(member.role)
              const isMe = member.user_id === profile?.id
              return (
                <tr key={member.id}>
                  <td>
                    {member.email} {isMe && <span className="muted">(você)</span>}
                  </td>
                  <td>
                    {editable ? (
                      <RoleSelect
                        aria-label={`Papel de ${member.email}`}
                        roles={roles}
                        value={member.role}
                        disabled={pending}
                        onChange={(event) =>
                          void run(() => changeRole(member, event.target.value as Role))
                        }
                      />
                    ) : (
                      ROLE_LABELS[member.role]
                    )}
                  </td>
                  <td>
                    {(editable || isMe) && (
                      <button
                        type="button"
                        aria-label={isMe ? undefined : `Remover ${member.email}`}
                        disabled={pending}
                        onClick={() => void run(() => remove(member))}
                      >
                        {isMe ? 'Sair da organização' : 'Remover'}
                      </button>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </>
  )
}
