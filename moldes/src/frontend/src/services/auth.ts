/** Accounts are handled by django-allauth, whose API is not part of our contract. */
import { ApiError } from './api'
import { withCsrf } from './csrf'

const BASE = '/_allauth/browser/v1/auth'

interface AllauthBody {
  errors?: { code: string; message: string }[]
  data?: { flows?: { id: string; is_pending?: boolean }[] }
}

export type LoginResult = 'authenticated' | 'email_not_verified'

async function send(method: string, path: string, body?: object) {
  const request = new Request(new URL(`${BASE}/${path}`, window.location.origin), {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body && JSON.stringify(body),
  })
  const response = await fetch(await withCsrf(request))
  const content: AllauthBody = await response.json().catch(() => ({}))
  if (response.status === 429) {
    throw new ApiError(429, 'too_many_requests', 'Muitas tentativas. Aguarde alguns minutos.')
  }
  if (content.errors?.length) {
    const message = content.errors.map((error) => error.message).join(' ')
    throw new ApiError(response.status, content.errors[0]!.code, message)
  }
  // allauth answers 401 when a step is still pending, and 409 when it no longer applies.
  if (!response.ok && response.status !== 401 && response.status !== 409) {
    throw new ApiError(response.status, 'unexpected', 'Algo deu errado. Tente de novo.')
  }
  const pending = content.data?.flows?.find((flow) => flow.is_pending)?.id
  return { status: response.status, pending }
}

export async function login(email: string, password: string): Promise<LoginResult> {
  const { pending } = await send('POST', 'login', { email, password })
  return pending === 'verify_email' ? 'email_not_verified' : 'authenticated'
}

export async function signUp(email: string, password: string): Promise<void> {
  await send('POST', 'signup', { email, password })
}

/** False when the email was confirmed but the person still has to sign in. */
export async function verifyEmail(code: string): Promise<boolean> {
  const { status } = await send('POST', 'email/verify', { key: code })
  if (status === 409) {
    throw new ApiError(409, 'expired', 'Esta confirmação expirou. Entre de novo para receber outro código.')
  }
  return status === 200
}

export async function requestPasswordReset(email: string): Promise<void> {
  await send('POST', 'password/request', { email })
}

export async function resetPassword(code: string, password: string): Promise<void> {
  const { status } = await send('POST', 'password/reset', { key: code, password })
  if (status === 409) {
    throw new ApiError(409, 'expired', 'Este código expirou. Peça outro.')
  }
}

export async function logout(): Promise<void> {
  await send('DELETE', 'session')
}
