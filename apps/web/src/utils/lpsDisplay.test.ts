import { describe, expect, it } from 'vitest'

import { isLpsClass, LPS_CLASS_PARAMETERS, separationVerdict } from './lpsDisplay'

describe('LPS class parameters', () => {
  it('carries IEC 62305-3:2024 Table 2 and Table 11 values for every class', () => {
    expect(LPS_CLASS_PARAMETERS).toEqual({
      I: { ki: 0.08, sphereRadiusM: 20 },
      II: { ki: 0.06, sphereRadiusM: 30 },
      III: { ki: 0.04, sphereRadiusM: 45 },
      IV: { ki: 0.04, sphereRadiusM: 60 },
    })
  })

  it('accepts only the four standard classes', () => {
    expect(['I', 'II', 'III', 'IV'].every(isLpsClass)).toBe(true)
    expect(['V', '', 'toString', null, 4].some(isLpsClass)).toBe(false)
  })
})

describe('separationVerdict', () => {
  it('never shows a WARNING result as a plain PASS', () => {
    expect(separationVerdict({ pass_compliance: true, status: 'WARNING' }).label).toBe(
      'REVIEW REQUIRED',
    )
  })

  it('keeps a shortfall visible when warnings exist', () => {
    expect(separationVerdict({ pass_compliance: false, status: 'WARNING' }).label).toBe(
      'FAIL, REVIEW WARNINGS',
    )
  })

  it('reports PASS and FAIL for calculated results', () => {
    expect(separationVerdict({ pass_compliance: true, status: 'CALCULATED' }).label).toBe('PASS')
    expect(separationVerdict({ pass_compliance: false, status: 'CALCULATED' }).label).toBe('FAIL')
  })
})
