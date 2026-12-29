import type { AuditEvent, Role } from '../../../services/api'
import { ROLE_LABELS } from '../../../shared/roles'

const LABELS: Record<string, string> = {
  'organization.created': 'Criou a organização',
  'member.role_changed': 'Mudou o papel de uma pessoa',
  'member.removed': 'Removeu uma pessoa',
  'invitation.created': 'Enviou um convite',
  'invitation.revoked': 'Cancelou um convite',
  'invitation.accepted': 'Aceitou um convite',
}

const roleLabel = (role: string) => ROLE_LABELS[role as Role] ?? role

/** Unknown actions show their code, so that nothing is hidden from the log. */
export function describeEvent({ action, details }: AuditEvent): string {
  const label = LABELS[action] ?? action
  if (details.from && details.to) {
    return `${label}: de ${roleLabel(details.from)} para ${roleLabel(details.to)}`
  }
  return details.role ? `${label}: ${roleLabel(details.role)}` : label
}
