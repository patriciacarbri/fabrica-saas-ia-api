import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

import { SessionProvider } from '../contexts/SessionContext'
import { routes } from './routes'

type Handler = (body: unknown) => [status: number, body?: unknown]

let handlers: Record<string, Handler>
let calls: string[]

const PROFILE = {
  id: 'user-1',
  email: 'ana@example.com',
  organizations: [{ id: 'org-1', name: 'Azul', role: 'owner' }],
  active_organization_id: 'org-1',
}

beforeEach(() => {
  calls = []
  document.cookie = 'csrftoken=token-1'
  vi.stubGlobal('fetch', async (request: Request) => {
    const key = `${request.method} ${new URL(request.url).pathname}`
    calls.push(key)
    const text = await request.clone().text()
    if (request.method !== 'GET') expect(request.headers.get('X-CSRFToken')).toBe('token-1')
    const handler = handlers[key]
    if (!handler) throw new Error(`Unexpected request: ${key}`)
    const [status, body] = handler(text ? JSON.parse(text) : undefined)
    return new Response(body === undefined ? null : JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    })
  })
})
afterEach(cleanup)

function open(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <SessionProvider>
      <RouterProvider router={router} />
    </SessionProvider>,
  )
  return router
}

const anonymous: Handler = () => [401, { code: 'not_authenticated', message: 'Entre.' }]

test('a signed-out person is sent to login and returns to the page they wanted', async () => {
  let signedIn = false
  handlers = {
    'GET /api/v1/me': (body) => (signedIn ? [200, PROFILE] : anonymous(body)),
    'POST /_allauth/browser/v1/auth/login': (body) => {
      expect(body).toEqual({ email: 'ana@example.com', password: 'secret' })
      signedIn = true
      return [200, {}]
    },
    'GET /api/v1/audit-events': () => [200, { items: [], count: 0 }],
  }
  const router = open('/auditoria')
  await userEvent.type(await screen.findByLabelText('E-mail'), 'ana@example.com')
  await userEvent.type(screen.getByLabelText('Senha'), 'secret')
  await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))
  await screen.findByRole('heading', { name: 'Auditoria' })
  expect(router.state.location.pathname).toBe('/auditoria')
})

test('login errors are announced', async () => {
  handlers = {
    'GET /api/v1/me': anonymous,
    'POST /_allauth/browser/v1/auth/login': () => [
      400,
      { errors: [{ code: 'email_password_mismatch', message: 'E-mail ou senha incorretos.' }] },
    ],
  }
  open('/entrar')
  await userEvent.type(screen.getByLabelText('E-mail'), 'ana@example.com')
  await userEvent.type(screen.getByLabelText('Senha'), 'wrong')
  await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))
  expect((await screen.findByText('E-mail ou senha incorretos.')).closest('[role=alert]')).toBeTruthy()
})

test('an unverified account is asked for the emailed code', async () => {
  handlers = {
    'GET /api/v1/me': anonymous,
    'POST /_allauth/browser/v1/auth/login': () => [
      401,
      { data: { flows: [{ id: 'login' }, { id: 'verify_email', is_pending: true }] } },
    ],
  }
  const router = open('/entrar?next=/convite')
  await userEvent.type(screen.getByLabelText('E-mail'), 'ana@example.com')
  await userEvent.type(screen.getByLabelText('Senha'), 'secret')
  await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))
  await screen.findByLabelText('Código')
  expect(router.state.location).toMatchObject({ pathname: '/confirmar-email', search: '?next=/convite' })
})

test('a person without an organization is asked to create one', async () => {
  handlers = {
    'GET /api/v1/me': () => [200, { ...PROFILE, organizations: [], active_organization_id: null }],
  }
  open('/')
  expect(await screen.findByRole('heading', { name: 'Crie sua organização' })).toBeTruthy()
})

test('members see the list without management controls', async () => {
  const member = { id: 'm-1', user_id: 'user-2', email: 'bia@example.com', role: 'owner' }
  handlers = {
    'GET /api/v1/me': () => [
      200,
      { ...PROFILE, organizations: [{ id: 'org-1', name: 'Azul', role: 'member' }] },
    ],
    'GET /api/v1/members': () => [200, [member]],
  }
  open('/')
  await screen.findByText('bia@example.com')
  expect(screen.queryByRole('combobox')).toBeNull()
  expect(screen.queryByRole('button', { name: /Remover/ })).toBeNull()
  expect(screen.queryByRole('heading', { name: 'Convidar' })).toBeNull()
  expect(calls).not.toContain('GET /api/v1/invitations')
})

test('the API message is shown when a change is refused', async () => {
  const me = { id: 'm-1', user_id: 'user-1', email: 'ana@example.com', role: 'owner' }
  const message = 'A organização precisa de ao menos um proprietário.'
  handlers = {
    'GET /api/v1/me': () => [200, PROFILE],
    'GET /api/v1/members': () => [200, [me]],
    'GET /api/v1/invitations': () => [200, []],
    'PATCH /api/v1/members/m-1': () => [409, { code: 'last_owner', message, fields: [] }],
  }
  open('/')
  const role = await screen.findByLabelText('Papel de ana@example.com')
  await userEvent.selectOptions(role, 'member')
  await screen.findByText(message)
  await waitFor(() => expect((role as HTMLSelectElement).value).toBe('owner'))
})

test.each(['/', '/convite'])('%s explains when the profile cannot be loaded', async (path) => {
  handlers = { 'GET /api/v1/me': () => [500] }
  open(path)
  expect(await screen.findByText(/Não foi possível carregar/)).toBeTruthy()
})
