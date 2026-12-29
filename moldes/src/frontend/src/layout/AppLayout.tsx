import { NavLink, Outlet, useNavigate } from 'react-router'

import { useSession } from '../contexts/SessionContext'
import { useAction } from '../hooks/useAction'
import { logout } from '../services/auth'
import { canManage } from '../shared/roles'

export function AppLayout() {
  const { activeOrganization, refresh } = useSession()
  const { pending, run } = useAction()
  const navigate = useNavigate()

  return (
    <>
      <header className="header">
        <div>
          <strong>{activeOrganization?.name}</strong>
          <nav aria-label="Principal">
            <NavLink to="/">Pessoas</NavLink>
            {canManage(activeOrganization?.role) && <NavLink to="/auditoria">Auditoria</NavLink>}
            <NavLink to="/organizacoes">Trocar organização</NavLink>
          </nav>
          <button
            type="button"
            disabled={pending}
            onClick={() =>
              void run(async () => {
                await logout()
                await refresh()
                await navigate('/entrar')
              })
            }
          >
            Sair
          </button>
        </div>
      </header>
      <main className="content" key={activeOrganization?.id}>
        <Outlet />
      </main>
    </>
  )
}
