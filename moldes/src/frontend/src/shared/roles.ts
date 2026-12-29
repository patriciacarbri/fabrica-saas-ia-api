import type { Role } from '../services/api'

export const ROLE_LABELS: Record<Role, string> = {
  owner: 'Proprietário',
  admin: 'Administrador',
  member: 'Membro',
}

/** Only decides what to show. The server is who enforces permissions. */
export function canManage(role: Role | undefined): boolean {
  return role === 'owner' || role === 'admin'
}

export function assignableRoles(role: Role | undefined): Role[] {
  return role === 'owner' ? ['member', 'admin', 'owner'] : ['member', 'admin']
}
