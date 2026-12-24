/** Display-only lookups and verdict wording shared by the GUI panels. */

export type LpsClass = 'I' | 'II' | 'III' | 'IV'

/** ki: IEC 62305-3:2024 Table 11; rolling sphere radius: Table 2. */
export const LPS_CLASS_PARAMETERS: Record<LpsClass, { ki: number; sphereRadiusM: number }> = {
  I: { ki: 0.08, sphereRadiusM: 20 },
  II: { ki: 0.06, sphereRadiusM: 30 },
  III: { ki: 0.04, sphereRadiusM: 45 },
  IV: { ki: 0.04, sphereRadiusM: 60 },
}

export function isLpsClass(value: unknown): value is LpsClass {
  return Object.keys(LPS_CLASS_PARAMETERS).includes(value as string)
}

export interface SeparationVerdict {
  label: 'PASS' | 'FAIL' | 'REVIEW REQUIRED' | 'FAIL, REVIEW WARNINGS'
  detail: string
  color: string
}

/**
 * Engine status WARNING means the result rests on assumed or unresolved inputs, so it is
 * never shown as a plain PASS. A shortfall stays visible even when warnings exist.
 */
export function separationVerdict(result: {
  pass_compliance: boolean
  status?: string
}): SeparationVerdict {
  const warning = result.status === 'WARNING'
  if (!result.pass_compliance) {
    return {
      label: warning ? 'FAIL, REVIEW WARNINGS' : 'FAIL',
      detail: 's_actual < s_required',
      color: '#ef4444',
    }
  }
  return warning
    ? { label: 'REVIEW REQUIRED', detail: 'engine WARNING, see calculation trace', color: '#f59e0b' }
    : { label: 'PASS', detail: 's_actual >= s_required', color: '#10b981' }
}
