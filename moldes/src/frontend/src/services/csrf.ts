const SAFE_METHODS = ['GET', 'HEAD', 'OPTIONS']

function readToken(): string | undefined {
  return document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)?.[1]
}

/** Adds Django's CSRF token to requests that change data, fetching it once if missing. */
export async function withCsrf(request: Request): Promise<Request> {
  if (SAFE_METHODS.includes(request.method)) return request
  if (!readToken()) await fetch('/_allauth/browser/v1/auth/session')
  request.headers.set('X-CSRFToken', readToken() ?? '')
  return request
}
