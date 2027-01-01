import { type Browser, devices, expect, type Page, test } from '@playwright/test'

// Seed accounts (apps/api/app/seed.py). Dev data only, never real people.
const BASE_URL = process.env.E2E_BASE_URL ?? 'http://localhost:5180'
const PASSWORD = process.env.E2E_PASSWORD ?? 'password123'
const REQUESTER = 'john@acme.example'
const ADMIN = 'admin@ticketing.example'
const AGENT = 'rahul@ticketing.example'
const TEAM = 'IT Helpdesk'
const CATEGORY = 'Software'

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

test('requester raises a ticket, engineer replies and resolves, requester confirms', async ({ browser }) => {
  const title = `Pay button does nothing ${Date.now()}`

  // 1. The requester raises a ticket with a file.
  const requester = await phone(browser, REQUESTER)
  await requester.goto('/tickets/new')
  await requester.getByLabel('Title').fill(title)
  await requester.getByLabel('Description').fill('I tap Pay on the checkout page and nothing happens.')
  await requester.getByLabel('Request type').click()
  await requester.getByRole('option', { name: 'Incident' }).click()
  await requester.getByLabel('Category', { exact: true }).click()
  await requester.getByRole('option', { name: CATEGORY }).click()
  await requester.getByLabel('Attach files').setInputFiles({
    name: 'steps.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('1. Open checkout\n2. Tap Pay\n3. Nothing happens\n'),
  })
  await expect(requester.getByRole('list', { name: 'Files to send' })).toContainText('steps.txt')
  await noSidewaysScroll(requester)
  await requester.getByRole('button', { name: 'Create ticket' }).click()

  await expect(requester.getByRole('heading', { name: title })).toBeVisible()
  // The new ticket's progress bar shows the first step as the current one.
  await expect(requester.getByRole('list', { name: 'Ticket progress' }).locator('[aria-current="step"]')).toContainText(
    'Received',
  )
  await expect(requester.getByRole('button', { name: /Download steps\.txt/ })).toBeVisible()
  const ticketUrl = requester.url()

  // 2. A new ticket has no team yet: the admin sends it to one.
  const admin = await phone(browser, ADMIN)
  await admin.goto(ticketUrl)
  await admin.getByRole('button', { name: 'Change', exact: true }).click()
  await admin.getByRole('dialog').getByLabel('Team').click()
  await admin.getByRole('option', { name: TEAM }).click()
  await admin.getByRole('dialog').getByRole('button', { name: 'Save' }).click()
  await expect(admin.getByRole('dialog')).toBeHidden()

  // 3. The engineer replies, takes the ticket and resolves it.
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

  // 4. The requester sees the reply, confirms the fix and rates the help.
  await requester.reload()
  await expect(requester.getByText('We found the bug and the fix is live now.')).toBeVisible()
  await expect(requester.getByText('Fixed: please confirm', { exact: true })).toBeVisible()
  await noSidewaysScroll(requester)
  await requester.getByRole('button', { name: "Yes, it's fixed" }).click()
  await expect(requester.getByText('Closed', { exact: true }).first()).toBeVisible()

  await requester.getByRole('button', { name: '5 stars' }).click()
  await requester.getByLabel('Comment (optional)').fill('Quick fix, thank you.')
  await requester.getByRole('button', { name: 'Send rating' }).click()
  await expect(requester.getByText('You rated this 5 out of 5')).toBeVisible()

  // 5. Staff see the rating too.
  await agent.reload()
  await expect(agent.getByRole('img', { name: '5 out of 5 stars' })).toBeVisible()
})
