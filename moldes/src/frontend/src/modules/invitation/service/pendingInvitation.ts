const KEY = 'pending-invitation'

/**
 * The token arrives after "#" and waits in this tab while the person signs in or signs up.
 * It never goes into the query string, which would reach server logs.
 */
export function readInvitationToken(): string | null {
  const token = window.location.hash.slice(1)
  if (token) sessionStorage.setItem(KEY, token)
  return token || sessionStorage.getItem(KEY)
}

export function forgetInvitationToken(): void {
  sessionStorage.removeItem(KEY)
}
