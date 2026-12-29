import type { SelectHTMLAttributes } from 'react'

import type { Role } from '../services/api'
import { ROLE_LABELS } from '../shared/roles'

interface Props extends SelectHTMLAttributes<HTMLSelectElement> {
  roles: Role[]
}

export function RoleSelect({ roles, ...select }: Props) {
  return (
    <select {...select}>
      {roles.map((role) => (
        <option key={role} value={role}>
          {ROLE_LABELS[role]}
        </option>
      ))}
    </select>
  )
}
