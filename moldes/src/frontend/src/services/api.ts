import createClient from 'openapi-fetch'

import type { components, paths } from './api-schema'
import { withCsrf } from './csrf'

export type Profile = components['schemas']['ProfileOut']
export type Organization = components['schemas']['OrganizationOut']
export type Member = components['schemas']['MemberOut']
export type Invitation = components['schemas']['InvitationOut']
export type AuditEvent = components['schemas']['AuditEventOut']
export type Role = components['schemas']['Role']

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message)
  }
}

export const api = createClient<paths>({
  baseUrl: window.location.origin,
  // Resolved on each call, so that tests can replace it.
  fetch: (request) => fetch(request),
})
api.use({ onRequest: ({ request }) => withCsrf(request) })

interface Result<Data> {
  data?: Data
  error?: unknown
  response: Response
}

/** Returns the data or throws an ApiError whose message can be shown to the user. */
export async function unwrap<Data>(request: Promise<Result<Data>>): Promise<Data> {
  const { data, error, response } = await request
  if (response.ok) return data as Data
  const { code, message } = (error ?? {}) as { code?: string; message?: string }
  throw new ApiError(
    response.status,
    code ?? 'unexpected',
    message ?? 'Algo deu errado. Tente de novo em instantes.',
  )
}
