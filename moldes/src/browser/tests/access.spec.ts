import { randomUUID } from 'node:crypto'

import { expect, test, type Page } from '@playwright/test'

const MAIL = 'http://mail:8025/api/v1'
const PASSWORD = randomUUID()

const newEmail = (name: string) => `${name}-${randomUUID().slice(0, 8)}@navegador.example`

/** The text of the first message to someone that matches, as the person would read it. */
async function readMail(page: Page, email: string, pattern: RegExp): Promise<string> {
  let found = ''
  await expect(async () => {
    const search = await page.request.get(`${MAIL}/search?query=to:${email}`)
    for (const { ID } of (await search.json()).messages) {
      const message = await (await page.request.get(`${MAIL}/message/${ID}`)).json()
      found ||= pattern.exec(message.Text)?.[1] ?? ''
    }
    expect(found).not.toBe('')
  }).toPass({ timeout: 15_000 })
  return found
}

async function signUp(page: Page, email: string) {
  await page.getByLabel('E-mail').fill(email)
  await page.getByLabel('Senha').fill(PASSWORD)
  await page.getByRole('button', { name: 'Criar conta' }).click()
  await expect(page.getByRole('heading', { name: 'Confirme seu e-mail' })).toBeVisible()
  await page.getByLabel('Código').fill(await readMail(page, email, /^\s*([A-Z0-9]{3,4}-?[A-Z0-9]{3,4})\s*$/m))
  await page.getByRole('button', { name: 'Confirmar' }).click()
}

test('uma pessoa cria a conta e a organização, convida outra e sai', async ({ page, browser }) => {
  const [ana, bia] = [newEmail('ana'), newEmail('bia')]
  await page.goto('/criar-conta')
  await signUp(page, ana)

  await expect(page.getByRole('heading', { name: 'Crie sua organização' })).toBeVisible()
  await page.getByLabel('Nome').fill('Azul')
  await page.getByRole('button', { name: 'Criar organização' }).click()
  await expect(page.getByRole('heading', { name: 'Pessoas' })).toBeVisible()

  await page.getByLabel('E-mail', { exact: true }).fill(bia)
  await page.getByLabel('Papel', { exact: true }).selectOption({ label: 'Membro' })
  await page.getByRole('button', { name: 'Enviar convite' }).click()
  await expect(page.getByRole('button', { name: `Cancelar convite de ${bia}` })).toBeVisible()

  // Another browser, with no session of the first person.
  const guest = await (await browser.newContext()).newPage()
  await guest.goto(await readMail(guest, bia, /(\/convite#\S+)/))
  await guest.getByRole('link', { name: 'criar conta' }).click()
  await signUp(guest, bia)
  await guest.getByRole('button', { name: 'Aceitar convite' }).click()
  await expect(guest.getByRole('heading', { name: 'Pessoas' })).toBeVisible()
  await expect(guest.getByRole('cell', { name: ana })).toBeVisible()
  await expect(guest.getByRole('button', { name: 'Enviar convite' })).toHaveCount(0)
  await expect(guest.getByRole('link', { name: 'Auditoria' })).toHaveCount(0)

  await page.getByRole('button', { name: 'Sair', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Entrar' })).toBeVisible()
  await page.goto('/')
  await expect(page).toHaveURL(/\/entrar/)
})
