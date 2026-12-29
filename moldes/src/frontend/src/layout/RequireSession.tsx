import { Navigate, Outlet, useLocation } from 'react-router'

import { LoadFailure } from '../components/LoadFailure'
import { useSession } from '../contexts/SessionContext'

/** Sends people to the step they are missing. The API refuses the data on its own. */
export function RequireSession({ organization = false }: { organization?: boolean }) {
  const { profile, activeOrganization, failed } = useSession()
  const { pathname } = useLocation()

  if (failed) {
    return (
      <main className="centered">
        <LoadFailure />
      </main>
    )
  }
  if (profile === undefined) return <main className="centered">Carregando…</main>
  if (profile === null) {
    return <Navigate to={`/entrar?next=${encodeURIComponent(pathname)}`} replace />
  }
  if (organization && !activeOrganization) return <Navigate to="/organizacoes" replace />
  return <Outlet />
}
