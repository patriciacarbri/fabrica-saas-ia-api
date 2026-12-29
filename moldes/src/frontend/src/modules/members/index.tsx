import { MemberList } from './components/MemberList'
import { InvitationPanel } from './components/InvitationPanel'
import { useSession } from '../../contexts/SessionContext'
import { canManage } from '../../shared/roles'

export function MembersModule() {
  const { activeOrganization } = useSession()
  return (
    <>
      <title>Pessoas</title>
      <h1>Pessoas</h1>
      <MemberList />
      {canManage(activeOrganization?.role) && <InvitationPanel />}
    </>
  )
}
