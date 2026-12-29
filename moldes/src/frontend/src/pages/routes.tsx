import { createBrowserRouter, type RouteObject } from 'react-router'

import { AppLayout } from '../layout/AppLayout'
import { RequireSession } from '../layout/RequireSession'
import AuditPage from './AuditPage'
import InvitationPage from './InvitationPage'
import LoginPage from './LoginPage'
import MembersPage from './MembersPage'
import NotFoundPage from './NotFoundPage'
import OrganizationsPage from './OrganizationsPage'
import PasswordResetPage from './PasswordResetPage'
import SignupPage from './SignupPage'
import VerifyEmailPage from './VerifyEmailPage'

export const routes: RouteObject[] = [
  { path: '/entrar', element: <LoginPage /> },
  { path: '/criar-conta', element: <SignupPage /> },
  { path: '/confirmar-email', element: <VerifyEmailPage /> },
  { path: '/recuperar-senha', element: <PasswordResetPage /> },
  { path: '/convite', element: <InvitationPage /> },
  {
    element: <RequireSession />,
    children: [{ path: '/organizacoes', element: <OrganizationsPage /> }],
  },
  {
    element: <RequireSession organization />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { path: '/', element: <MembersPage /> },
          { path: '/auditoria', element: <AuditPage /> },
        ],
      },
    ],
  },
  { path: '*', element: <NotFoundPage /> },
]

export const router = createBrowserRouter(routes)
