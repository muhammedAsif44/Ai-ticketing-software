import { type Browser, devices, expect, type Page, test } from '@playwright/test'

// Seed accounts (apps/api/app/seed.py). Dev data only, never real people.
const BASE_URL = process.env.E2E_BASE_URL ?? 'http://localhost:5180'
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123'
const CUSTOMER = 'john@acme.example'
const AGENT = 'rahul@ticketing.example'
const PROJECT = 'Acme Web Portal'

/** A fresh, signed-in phone: its own cookies, so two people can act at once. */
async function phone(browser: Browser, email: string): Promise<Page> {
  const context = await browser.newContext({ ...devices['Pixel 7'], baseURL: BASE_URL })
  const page = await context.newPage()
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.waitForURL(`${BASE_URL}/`)
  return page
}

async function noSidewaysScroll(page: Page): Promise<void> {
  const fits = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)
  expect(fits, 'page is wider than the phone screen').toBe(true)
}

test('customer raises a ticket, agent replies and resolves, customer confirms', async ({ browser }) => {
  const title = `Pay button does nothing ${Date.now()}`

  // 1. The customer raises a ticket with a file.
  const customer = await phone(browser, CUSTOMER)
  await customer.goto('/tickets/new')
  await customer.getByLabel('Project').click()
  await customer.getByRole('option', { name: PROJECT }).click()
  await customer.getByLabel('Title').fill(title)
  await customer.getByLabel('Description').fill('I tap Pay on the checkout page and nothing happens.')
  await customer.getByLabel('Type').click()
  await customer.getByRole('option', { name: 'Bug' }).click()
  await customer.getByLabel('Attach files').setInputFiles({
    name: 'steps.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('1. Open checkout\n2. Tap Pay\n3. Nothing happens\n'),
  })
  await expect(customer.getByRole('list', { name: 'Files to send' })).toContainText('steps.txt')
  await noSidewaysScroll(customer)
  await customer.getByRole('button', { name: 'Create ticket' }).click()

  await expect(customer.getByRole('heading', { name: title })).toBeVisible()
  // The new ticket's progress bar shows the first step as the current one.
  await expect(customer.getByRole('list', { name: 'Ticket progress' }).locator('[aria-current="step"]')).toContainText(
    'Received',
  )
  await expect(customer.getByRole('button', { name: /Download steps\.txt/ })).toBeVisible()
  const ticketUrl = customer.url()

  // 2. The agent replies, takes the ticket and resolves it.
  const agent = await phone(browser, AGENT)
  await agent.goto(ticketUrl)
  await expect(agent.getByRole('heading', { name: title })).toBeVisible()
  await agent.getByLabel('Reply').fill('Thanks. We found the bug and the fix is live now.')
  await agent.getByRole('button', { name: 'Send reply' }).click()
  await expect(agent.getByText('We found the bug and the fix is live now.')).toBeVisible()
  await agent.getByRole('button', { name: 'Assign to me' }).click()
  await agent.getByRole('button', { name: 'Start work', exact: true }).click()
  await agent.getByRole('button', { name: 'Resolve', exact: true }).click()
  await expect(agent.getByText('Resolved', { exact: true }).first()).toBeVisible()

  // 3. The customer sees the reply, confirms the fix and rates the help.
  await customer.reload()
  await expect(customer.getByText('We found the bug and the fix is live now.')).toBeVisible()
  await expect(customer.getByText('Fixed: please confirm', { exact: true })).toBeVisible()
  await noSidewaysScroll(customer)
  await customer.getByRole('button', { name: "Yes, it's fixed" }).click()
  await expect(customer.getByText('Closed', { exact: true }).first()).toBeVisible()

  await customer.getByRole('button', { name: '5 stars' }).click()
  await customer.getByLabel('Comment (optional)').fill('Quick fix, thank you.')
  await customer.getByRole('button', { name: 'Send rating' }).click()
  await expect(customer.getByText('You rated this 5 out of 5')).toBeVisible()

  // 4. Staff see the rating too.
  await agent.reload()
  await expect(agent.getByRole('img', { name: '5 out of 5 stars' })).toBeVisible()
})
