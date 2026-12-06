import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  loadProjectFromFile,
  loadProjectFromLocalStorage,
  saveProjectToLocalStorage,
  type AegisProjectFile,
} from './projectStorage'

const STORAGE_KEY = 'aegislps_active_project'

const project: AegisProjectFile = {
  schema_version: '1.0.0',
  application_version: '1.0.0-alpha.1',
  standards_baseline: 'IEC 62305:2024 Suite',
  project_id: 'test-project-1234',
  name: 'Test Facility',
  lps_class: 'II',
  building: {
    length_m: 32,
    width_m: 18,
    height_m: 14,
    roof_type: 'flat',
  },
  soil_resistivity_ohm_m: 125,
  physical_clearance_m: 0.75,
  created_at: '2026-01-15T12:00:00.000Z',
  updated_at: '2026-01-15T12:30:00.000Z',
}

afterEach(() => {
  localStorage.clear()
})

describe('project file and browser storage', () => {
  it('loads and preserves a valid project file', async () => {
    const file = new File([JSON.stringify(project)], 'facility.lps', {
      type: 'application/json',
    })

    await expect(loadProjectFromFile(file)).resolves.toEqual(project)
  })

  it('rejects malformed project JSON', async () => {
    const file = new File(['{not valid JSON'], 'broken.lps')

    await expect(loadProjectFromFile(file)).rejects.toBeInstanceOf(SyntaxError)
  })

  it('rejects files without required building and LPS class values', async () => {
    const file = new File([JSON.stringify({ name: 'Incomplete' })], 'incomplete.lps')

    await expect(loadProjectFromFile(file)).rejects.toThrow(
      'Missing required building or LPS class attributes',
    )
  })

  it('round-trips project JSON through localStorage', () => {
    saveProjectToLocalStorage(project)

    expect(localStorage.getItem(STORAGE_KEY)).toBe(JSON.stringify(project))
    expect(loadProjectFromLocalStorage()).toEqual(project)
  })

  it('returns null when no project is stored or stored JSON is corrupted', () => {
    const consoleError = vi.spyOn(console, 'error').mockImplementation(() => undefined)

    expect(loadProjectFromLocalStorage()).toBeNull()

    localStorage.setItem(STORAGE_KEY, '{bad JSON')
    expect(loadProjectFromLocalStorage()).toBeNull()
    expect(consoleError).toHaveBeenCalledOnce()
  })
})
