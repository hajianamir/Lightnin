/**
 * AegisLPS GUI end-to-end verification (Phase 9 / D-016 evidence).
 *
 * Boots the real FastAPI service and the real Vite dev server, drives the
 * built application in a real Chromium browser, and asserts the D-016 fixes
 * plus core user flows:
 *
 *   1. Application renders (title/header), then the project wizard configures,
 *      creates, saves, and runs a real project through the shared API.
 *   1a. D-036: the wizard's automatic run belongs to the wizard's inputs, and
 *       editing an input marks the displayed results stale until recompute.
 *   2. "Compute All Solvers" produces scoped statuses without solver-error banners.
 *   3. Report snapshot has no fabricated values and DOCX/PDF browser downloads
 *      are byte-checked and persisted as CI artifacts.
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
import { appendFile, mkdir, readFile, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { setTimeout as sleep } from 'node:timers/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..')
const API_PORT = 8000
const WEB_PORT = 5173
const BASE_URL = `http://127.0.0.1:${WEB_PORT}`

const failures = []
const checkResults = []
let step = 0
function check(name, ok, detail = '') {
  step += 1
  const status = ok ? 'PASS' : 'FAIL'
  const rendered = `[e2e ${String(step).padStart(2, '0')}] ${status} — ${name}${detail ? ` (${detail})` : ''}`
  console.log(rendered)
  checkResults.push({ status, name, detail })
  if (!ok) {
    failures.push(name)
    console.error(`::error title=GUI E2E assertion failed::${name}${detail ? ` — ${detail}` : ''}`)
  }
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

async function captureBrowserDownload(page, buttonName) {
  try {
    const downloadPromise = page.waitForEvent('download', { timeout: 45000 })
    await page.getByRole('button', { name: buttonName }).click()
    const download = await downloadPromise
    const tempPath = await download.path()
    if (!tempPath) throw new Error('browser did not provide a download path')
    const bytes = await readFile(tempPath)
    const artifactDir = process.env.AEGISLPS_E2E_ARTIFACT_DIR || path.join(tmpdir(), 'aegislps-gui-e2e-artifacts')
    await mkdir(artifactDir, { recursive: true })
    const artifactPath = path.join(artifactDir, download.suggestedFilename())
    await writeFile(artifactPath, bytes)
    return { filename: download.suggestedFilename(), bytes, artifactPath, error: '' }
  } catch (err) {
    return { filename: '', bytes: Buffer.alloc(0), artifactPath: '', error: String(err) }
  }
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

  // 3.1a Full project creation/configuration wizard; finish applies its values
  // to the shared UI state before the real solver/API flow below.
  await page.getByRole('button', { name: /New Project Wizard/ }).click()
  const wizard = page.getByTestId('project-wizard')
  check('project wizard opens at step 1', (await wizard.innerText()).includes('Step 1 of 5'))
  await wizard.getByTestId('wizard-project-name').fill('E2E Wizard Substation')
  await wizard.getByTestId('wizard-lps-class').selectOption('II')
  check(
    'wizard captures project name and LPS class',
    (await wizard.getByTestId('wizard-project-name').inputValue()) === 'E2E Wizard Substation' &&
      (await wizard.getByTestId('wizard-lps-class').inputValue()) === 'II',
  )
  await wizard.getByRole('button', { name: 'Next Step' }).click()
  await wizard.getByTestId('wizard-length').fill('38')
  await wizard.getByTestId('wizard-width').fill('22')
  await wizard.getByTestId('wizard-height').fill('18')
  await wizard.getByTestId('wizard-roof-type').selectOption('flat')
  check(
    'wizard configures building dimensions and roof',
    (await wizard.getByTestId('wizard-length').inputValue()) === '38' &&
      (await wizard.getByTestId('wizard-width').inputValue()) === '22' &&
      (await wizard.getByTestId('wizard-height').inputValue()) === '18' &&
      (await wizard.getByTestId('wizard-roof-type').inputValue()) === 'flat',
  )
  await wizard.getByRole('button', { name: 'Next Step' }).click()
  await wizard.getByTestId('wizard-air-method').selectOption('sphere')
  await wizard.getByTestId('wizard-rod-height').fill('3.0')
  const wizardAirMethod = await wizard.getByTestId('wizard-air-method').inputValue()
  const wizardRodHeight = await wizard.getByTestId('wizard-rod-height').inputValue()
  check('wizard configures air-termination method',
    wizardAirMethod === 'sphere' && Number(wizardRodHeight) === 3,
    `method=${wizardAirMethod}, rodHeight=${wizardRodHeight}`)
  await wizard.getByRole('button', { name: 'Next Step' }).click()
  await wizard.getByTestId('wizard-soil-resistivity').fill('180')
  await wizard.getByTestId('wizard-earthing-type').selectOption('type_b_ring')
  check('wizard configures earthing inputs',
    (await wizard.getByTestId('wizard-soil-resistivity').inputValue()) === '180' &&
      (await wizard.getByTestId('wizard-earthing-type').inputValue()) === 'type_b_ring')
  await wizard.getByRole('button', { name: 'Next Step' }).click()
  await wizard.getByTestId('wizard-target-name').fill('Rooftop HVAC Unit')
  await wizard.getByTestId('wizard-clearance').fill('1.5')
  check('wizard configures target and clearance',
    (await wizard.getByTestId('wizard-target-name').inputValue()) === 'Rooftop HVAC Unit' &&
      (await wizard.getByTestId('wizard-clearance').inputValue()) === '1.5')
  await wizard.getByRole('button', { name: 'Initialize Project in 3D' }).click()
  await wizard.waitFor({ state: 'hidden', timeout: 10000 })
  const appliedGeometry =
    (await page.locator('aside input[type="number"]').nth(0).inputValue()) === '38' &&
    (await page.locator('aside input[type="number"]').nth(1).inputValue()) === '22' &&
    (await page.locator('aside input[type="number"]').nth(2).inputValue()) === '18' &&
    (await page.locator('aside select').first().inputValue()) === 'II'
  check('wizard creates project and applies class/geometry to workspace', appliedGeometry)
  const appliedSiteInputs =
    (await page.locator('aside input[type="number"]').nth(3).inputValue()) === '1.5' &&
    (await page.locator('aside input[type="number"]').nth(4).inputValue()) === '180'
  check('wizard applies clearance and soil inputs to workspace', appliedSiteInputs)
  const lpsDownload = await captureBrowserDownload(page, 'Save Project (.lps)')
  let exportedProject = null
  try {
    exportedProject = JSON.parse(lpsDownload.bytes.toString('utf8'))
  } catch {
    exportedProject = null
  }
  check(
    'wizard project export preserves name and configured building values',
    exportedProject?.name === 'E2E Wizard Substation' &&
      exportedProject?.building?.length_m === 38 &&
      exportedProject?.building?.width_m === 22 &&
      exportedProject?.building?.height_m === 18,
  )
  check('wizard project export saved as CI artifact', existsSync(lpsDownload.artifactPath))

  // D-036: the wizard's automatic solver run must use the wizard's inputs
  // (clearance 1.5 m), not the previous render's state (default 1.1 m).
  // Badge invariant: required + margin = actual clearance passed to the API.
  try {
    await page.waitForFunction(
      () => document.body.innerText.includes('SEPARATION:'),
      { timeout: 60000 },
    )
  } catch {
    /* absence is reported by the check below */
  }
  const autoRunBadge = await page.evaluate(() => {
    const m = document.body.innerText.match(/Req: ([\d.]+)m \| Margin: ([-\d.]+)m/)
    return m ? { req: parseFloat(m[1]), margin: parseFloat(m[2]) } : null
  })
  check(
    'wizard automatic solver run uses the wizard clearance (D-036)',
    autoRunBadge !== null && Math.abs(autoRunBadge.req + autoRunBadge.margin - 1.5) < 0.002,
    autoRunBadge
      ? `req=${autoRunBadge.req} margin=${autoRunBadge.margin} sum=${autoRunBadge.req + autoRunBadge.margin}`
      : 'badge not found',
  )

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

  // The Separation tab must state the sidebar verdict, never a plain PASS for a WARNING (D-035).
  await page.getByRole('button', { name: 'Separation (s)' }).click()
  const verdicts = await page.evaluate(() => {
    const text = document.body.innerText
    return {
      sidebar: text.match(/SEPARATION: ([A-Z, ]+) \(/)?.[1],
      tab: text.match(/Separation Check: ([A-Z, ]+) \(/)?.[1],
    }
  })
  check(
    'separation tab verdict matches the sidebar badge',
    Boolean(verdicts.tab) && verdicts.tab === verdicts.sidebar,
    JSON.stringify(verdicts),
  )

  // D-036: editing an input must mark the existing results stale, and a
  // recompute with the new inputs must clear the warning.
  await page.locator('aside select').first().selectOption('III')
  let staleBannerShown = false
  try {
    await page.waitForFunction(
      () => document.body.innerText.includes('may not match the current inputs'),
      { timeout: 10000 },
    )
    staleBannerShown = true
  } catch {
    staleBannerShown = false
  }
  check('editing an input shows the stale-results banner (D-036)', staleBannerShown)
  const staleBadgeText = await page.evaluate(
    () => document.body.innerText.match(/SEPARATION: (PASS|FAIL|REVIEW REQUIRED)[^\n]*/)?.[0] || '',
  )
  check(
    'stale separation badge keeps the verdict and says STALE',
    /SEPARATION: (PASS|FAIL|REVIEW REQUIRED)/.test(staleBadgeText) && staleBadgeText.includes('STALE'),
    staleBadgeText || 'not found',
  )
  await page.getByRole('button', { name: 'Compute All Solvers' }).click()
  let staleBannerCleared = false
  try {
    await page.waitForFunction(
      () => !document.body.innerText.includes('may not match the current inputs'),
      { timeout: 90000 },
    )
    staleBannerCleared = true
  } catch {
    staleBannerCleared = false
  }
  check('recompute clears the stale-results banner (D-036)', staleBannerCleared)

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
  check('wizard geometry appears in report snapshot', body.includes('38m x 22m x 18m'))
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

  // Download reports through the real UI/API path, verify their bytes, and
  // persist the exact files so CI uploads an inspectable artifact.
  const docxDownload = await captureBrowserDownload(page, 'Export DOCX Report')
  const docxHasZipHeader = docxDownload.bytes.subarray(0, 4).equals(Buffer.from([0x50, 0x4b, 0x03, 0x04]))
  check('DOCX browser download has OOXML ZIP signature', docxHasZipHeader, docxDownload.error)
  check('DOCX browser download saved as CI artifact', existsSync(docxDownload.artifactPath))
  const pdfDownload = await captureBrowserDownload(page, 'Export PDF Report')
  const pdfHasSignature = pdfDownload.bytes.subarray(0, 5).equals(Buffer.from('%PDF-'))
  const pdfHasEof = pdfDownload.bytes.subarray(-2048).includes(Buffer.from('%%EOF'))
  check('PDF browser download has PDF signature and EOF marker', pdfHasSignature && pdfHasEof, pdfDownload.error)
  check('PDF browser download saved as CI artifact', existsSync(pdfDownload.artifactPath))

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

  // The zoned-risk preset is the IEC 62305-2:2024 Annex F house: Table F.8 gives R = 1.793e-5.
  await page.locator('main select').selectOption('zoned-risk-2024')
  await page.getByRole('button', { name: 'Run', exact: true }).click()
  let zonedRisk = NaN
  try {
    const handle = await page.waitForFunction(
      () => {
        const pre = [...document.querySelectorAll('pre')].find((p) => p.innerText.includes('"risk_total"'))
        return pre ? JSON.parse(pre.innerText).zones[0].risk_total : null
      },
      { timeout: 30000 },
    )
    zonedRisk = await handle.jsonValue()
  } catch {
    zonedRisk = NaN
  }
  check('zoned-risk preset returns the Annex F house risk', Math.abs(zonedRisk - 1.793e-5) < 1.5e-8, String(zonedRisk))

  // Class IV must be selectable with its own Table 2 radius (D-035).
  await page.locator('aside select').first().selectOption('IV')
  await page.getByRole('button', { name: 'Reports & Export' }).click()
  body = await page.evaluate(() => document.body.innerText)
  check('class IV shows ki=0.04 and R=60m', /Class IV \(ki=0\.04 .*R=60m/.test(body), body.match(/Protection Level:[^\n]*/)?.[0] || '')

  // 3.6 Global forbidden-string sweep over the whole rendered page.
  body = await page.evaluate(() => document.body.innerText)
  const forbidden = ['3a0e5fd3', '+0.35m margin', '1.83 ohm', '95% Confidence', 'COMPLIANT (PASS)', 'VIOLATION DETECTED']
  const found = forbidden.filter((s) => body.includes(s))
  check('forbidden fabricated strings absent from page', found.length === 0, found.join(', '))

  // 3.7 Uncaught page errors: report, do not mask.
  check('no uncaught page errors', consoleErrors.length === 0, consoleErrors.slice(0, 2).join(' | '))

  await browser.close()

  if (process.env.GITHUB_STEP_SUMMARY) {
    const rows = checkResults.map(({ status, name, detail }) =>
      `| ${status} | ${name.replaceAll('|', '\\|')} | ${detail.replaceAll('|', '\\|')} |`,
    )
    await appendFile(
      process.env.GITHUB_STEP_SUMMARY,
      `\n### GUI E2E assertions (${checkResults.length})\n\n| Result | Check | Detail |\n|---|---|---|\n${rows.join('\n')}\n`,
    )
  }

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
  .catch(async (err) => {
    const message = String(err?.message || err)
    console.error('GUI E2E: FATAL', err)
    console.error(`::error title=GUI E2E fatal::${message}`)
    failures.push(`fatal: ${message}`)
    if (process.env.GITHUB_STEP_SUMMARY) {
      await appendFile(process.env.GITHUB_STEP_SUMMARY, `\n### GUI E2E fatal error\n\n${message}\n`)
    }
    process.exitCode = 1
  })
  .finally(cleanup)

process.on('SIGINT', () => {
  cleanup()
  process.exit(130)
})
