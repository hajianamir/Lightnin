/**
 * AegisLPS GUI end-to-end verification (Phase 9 / D-016 evidence).
 *
 * Boots the real FastAPI service and the real Vite dev server, drives the
 * built application in a real Chromium browser, and asserts the D-016 fixes
 * plus core user flows:
 *
 *   1. Application renders (title/header).
 *   2. "Compute All Solvers" produces the scoped separation badge vocabulary.
 *   3. Report snapshot shows no fabricated values (checksum / margin / earthing
 *      placeholder) and carries the keyed-HMAC disclosure.
 *   4. UQ tab labels percentiles as percentiles, never as "95% Confidence".
 *   5. Calculations (API) tab runs a real preset against the live API.
 *   6. Forbidden strings never appear anywhere in the rendered page.
 *
 * Browser resolution:
 *   - official `playwright` package with installed browsers (GitHub Actions), else
 *   - `@sparticuz/chromium` + `playwright-core` (sandboxed environments that
 *     cannot download browsers; NSS/NSPR provided via LD_LIBRARY_PATH if set).
 *
 * Exit code 0 only when every assertion passes. Failures are printed, never
 * retried away.
 */
import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { setTimeout as sleep } from 'node:timers/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..')
const API_PORT = 8000
const WEB_PORT = 5173
const BASE_URL = `http://127.0.0.1:${WEB_PORT}`

const failures = []
let step = 0
function check(name, ok, detail = '') {
  step += 1
  const status = ok ? 'PASS' : 'FAIL'
  console.log(`[e2e ${String(step).padStart(2, '0')}] ${status} — ${name}${detail ? ` (${detail})` : ''}`)
  if (!ok) failures.push(name)
}

const children = []
function spawnManaged(cmd, args, opts) {
  const child = spawn(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], detached: true, ...opts })
  child.stdout.on('data', () => {})
  child.stderr.on('data', () => {})
  children.push(child)
  return child
}

async function waitForHttp(url, timeoutMs = 60000) {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    try {
      const res = await fetch(url)
      if (res.ok) return true
    } catch {
      /* not up yet */
    }
    await sleep(500)
  }
  return false
}

async function launchBrowser() {
  // 1) Official playwright (CI: `npx playwright install chromium` already ran).
  if (process.env.E2E_FORCE_SPARTICUZ !== '1') {
    try {
      const pw = await import('playwright')
      const browser = await pw.chromium.launch({ headless: true })
      console.log('[e2e] browser: official playwright chromium')
      return browser
    } catch (err) {
      console.log(`[e2e] official playwright unavailable (${String(err).split('\n')[0]}); trying @sparticuz/chromium`)
    }
  }
  // 2) @sparticuz/chromium (ships inside the npm tarball; no CDN download).
  const pw = await import('playwright-core')
  const sparticuz = (await import('@sparticuz/chromium')).default
  const executablePath = await sparticuz.executablePath()
  const env = { ...process.env }
  if (process.env.E2E_NSS_LIB_DIR && !env.LD_LIBRARY_PATH?.includes(process.env.E2E_NSS_LIB_DIR)) {
    env.LD_LIBRARY_PATH = `${process.env.E2E_NSS_LIB_DIR}:${env.LD_LIBRARY_PATH || ''}`
  }
  const browser = await pw.chromium.launch({
    executablePath,
    args: sparticuz.args,
    headless: true,
    env,
  })
  console.log('[e2e] browser: @sparticuz/chromium')
  return browser
}

async function main() {
  // --- 1. Real API service -------------------------------------------------
  const apiKey = process.env.AEGISLPS_INTEGRITY_KEY || 'e2e-local-key-0123456789abcdef0123456789abcdef'
  // Prefer the project venv (local sandbox); fall back to PATH (GitHub Actions).
  const venvUvicorn = path.join(ROOT, '.venv', 'bin', 'uvicorn')
  const uvicornBin = existsSync(venvUvicorn) ? venvUvicorn : 'uvicorn'
  spawnManaged(
    uvicornBin,
    ['aegislps_api.main:app', '--host', '127.0.0.1', '--port', String(API_PORT), '--log-level', 'warning'],
    { cwd: ROOT, env: { ...process.env, AEGISLPS_INTEGRITY_KEY: apiKey } },
  )
  const apiUp = await waitForHttp(`http://127.0.0.1:${API_PORT}/health`)
  check('API service is healthy', apiUp)
  if (!apiUp) throw new Error('API service did not start')

  // --- 2. Real Vite dev server (proxies /api to the service) ---------------
  spawnManaged('npm', ['run', 'dev', '--workspace=apps/web'], { cwd: ROOT, env: { ...process.env } })
  const webUp = await waitForHttp(`${BASE_URL}/`, 90000)
  check('Vite dev server is serving the app', webUp)
  if (!webUp) throw new Error('Vite dev server did not start')

  // --- 3. Real browser against the real stack ------------------------------
  const browser = await launchBrowser()
  const page = await browser.newPage()
  const consoleErrors = []
  page.on('pageerror', (err) => consoleErrors.push(String(err)))

  await page.goto(BASE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 })

  // 3.1 Application renders.
  const title = await page.title()
  check('page title identifies AegisLPS', title.includes('AegisLPS'), title)
  await page.getByText('AegisLPS', { exact: true }).first().waitFor({ timeout: 30000 })
  check('header brand renders', true)

  // 3.2 Compute All Solvers → scoped separation badge vocabulary.
  await page.getByRole('button', { name: 'Compute All Solvers' }).click()
  const badgeRe = /SEPARATION: (PASS|FAIL|REVIEW REQUIRED)/
  let badgeText = ''
  try {
    await page.waitForFunction(
      () => document.body.innerText.includes('SEPARATION:'),
      { timeout: 60000 },
    )
    badgeText = (await page.evaluate(() => document.body.innerText.match(/SEPARATION: (PASS|FAIL|REVIEW REQUIRED)/)?.[0])) || ''
  } catch {
    badgeText = ''
  }
  check('separation badge uses scoped vocabulary', badgeRe.test(badgeText), badgeText || 'not found')

  // Solver pipeline must not surface any API/payload error banner (D-020).
  let body = await page.evaluate(() => document.body.innerText)
  const solverErr = body.match(/(Separation|Nodal kc|Earthing) calculation failed[^\n]*/)
  check('no solver error banner after Compute All Solvers', !solverErr, solverErr?.[0] || '')

  // Nodal tab shows a converged result (validates the nodal payload contract).
  await page.getByRole('button', { name: 'Nodal (kc)' }).click()
  await sleep(400)
  body = await page.evaluate(() => document.body.innerText)
  check('nodal tab reports CONVERGED', body.includes('CONVERGED'), body.match(/Status:[^\n]*/)?.[0] || '')
  await page.getByRole('button', { name: 'Earthing & Potentials' }).click()
  await sleep(400)
  body = await page.evaluate(() => document.body.innerText)
  check('earthing tab shows a computed status', /Status:\s*\w/.test(body) && !body.includes('Earthing calculation failed'),
    body.match(/Earthing calculation failed[^\n]*/)?.[0] || '')

  // 3.3 Reports tab — no fabricated values; keyed-HMAC disclosure present.
  await page.getByRole('button', { name: 'Reports & Export' }).click()
  await sleep(500)
  body = await page.evaluate(() => document.body.innerText)
  check('report snapshot discloses server-side keyed HMAC requirement', body.includes('keyed HMAC'))
  check('no fabricated checksum digest rendered', !body.includes('3a0e5fd3'))
  check('no hardcoded separation margin rendered', !body.includes('+0.35m margin'))
  check('no earthing placeholder rendered', !body.includes('1.83 ohm'))
  check(
    'ki shown per LPS class with clause reference',
    /ki=0\.0(8|6|4)/.test(body) && body.includes('Table 11'),
  )
  check(
    'earthing value scoped (no unscoped "< 10 ohm" claim)',
    !body.includes('Compliant < 10 ohm'),
  )

  // 3.4 UQ tab — percentile wording, never "95% Confidence".
  await page.getByRole('button', { name: 'UQ & Sensitivity' }).click()
  await sleep(500)
  body = await page.evaluate(() => document.body.innerText)
  check('UQ tab present', body.includes('Uncertainty Quantification'))
  if (!body.includes('95th percentile')) {
    // (Re)run the solver pipeline and wait for the UQ result to render.
    await page.getByRole('button', { name: 'Compute All Solvers' }).click()
    try {
      await page.waitForFunction(
        () => document.body.innerText.includes('95th percentile'),
        { timeout: 90000 },
      )
    } catch {
      /* fall through to assertions with diagnostics */
    }
  }
  body = await page.evaluate(() => document.body.innerText)
  check('P95 labelled as percentile of simulated distribution', body.includes('95th percentile'))
  check('no UQ error banner rendered', !body.includes('UQ calculation failed'),
    body.includes('UQ calculation failed') ? body.match(/UQ calculation failed[^\n]*/)?.[0] : '')
  check('no "95% Confidence" wording anywhere', !body.includes('95% Confidence'))

  // 3.5 Calculations (API) tab — run a real preset end-to-end.
  await page.getByRole('button', { name: 'Calculations (API)' }).click()
  await sleep(300)
  body = await page.evaluate(() => document.body.innerText)
  check('calculations tab renders endpoint runner', body.includes('Direct API Calculations'))
  await page.getByRole('button', { name: 'Run', exact: true }).click()
  let resultShown = false
  try {
    await page.waitForFunction(
      () => {
        const pres = [...document.querySelectorAll('pre')]
        return pres.some((p) => p.innerText.includes('"status"') || p.innerText.includes('"ok"') || p.innerText.includes('"protected"'))
      },
      { timeout: 30000 },
    )
    resultShown = true
  } catch {
    resultShown = false
  }
  check('preset run returns live API JSON result', resultShown)

  // 3.6 Global forbidden-string sweep over the whole rendered page.
  body = await page.evaluate(() => document.body.innerText)
  const forbidden = ['3a0e5fd3', '+0.35m margin', '1.83 ohm', '95% Confidence', 'COMPLIANT (PASS)', 'VIOLATION DETECTED']
  const found = forbidden.filter((s) => body.includes(s))
  check('forbidden fabricated strings absent from page', found.length === 0, found.join(', '))

  // 3.7 Uncaught page errors: report, do not mask.
  check('no uncaught page errors', consoleErrors.length === 0, consoleErrors.slice(0, 2).join(' | '))

  await browser.close()

  console.log('')
  if (failures.length === 0) {
    console.log(`GUI E2E: ALL ${step} CHECKS PASSED`)
    process.exitCode = 0
  } else {
    console.log(`GUI E2E: ${failures.length}/${step} CHECKS FAILED:`)
    for (const f of failures) console.log(`  - ${f}`)
    process.exitCode = 1
  }
}

function cleanup() {
  for (const child of children) {
    try {
      // Kill the whole process group: npm/vite and uvicorn spawn grandchildren.
      process.kill(-child.pid, 'SIGTERM')
    } catch {
      try {
        child.kill('SIGTERM')
      } catch {
        /* already gone */
      }
    }
  }
  setTimeout(() => {
    for (const child of children) {
      try {
        process.kill(-child.pid, 'SIGKILL')
      } catch {
        /* already gone */
      }
    }
    process.exit(process.exitCode ?? 0)
  }, 3000).unref()
}

main()
  .catch((err) => {
    console.error('GUI E2E: FATAL', err)
    failures.push(`fatal: ${err?.message || err}`)
    process.exitCode = 1
  })
  .finally(cleanup)

process.on('SIGINT', () => {
  cleanup()
  process.exit(130)
})
