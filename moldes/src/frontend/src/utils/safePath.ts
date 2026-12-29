/** Accepts only addresses of this site, so that a link cannot send people elsewhere. */
export function safePath(target: string | null, fallback = '/'): string {
  if (!target) return fallback
  try {
    const url = new URL(target, window.location.origin)
    if (url.origin !== window.location.origin) return fallback
    return url.pathname + url.search + url.hash
  } catch {
    return fallback
  }
}
