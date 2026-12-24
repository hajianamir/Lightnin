import { describe, expect, it } from 'vitest'

import { solverInputsKey, type SolverInputs } from './solverInputs'

const base: SolverInputs = {
  lpsClass: 'II',
  buildingLength: 38,
  buildingWidth: 22,
  buildingHeight: 18,
  physicalClearance: 1.5,
  soilResistivity: 180,
}

describe('solverInputsKey (D-036)', () => {
  it('is stable for identical input sets', () => {
    expect(solverInputsKey({ ...base })).toBe(solverInputsKey({ ...base }))
  })

  it('changes when any solver-visible field changes', () => {
    const variants: SolverInputs[] = [
      { ...base, lpsClass: 'III' },
      { ...base, buildingLength: 39 },
      { ...base, buildingWidth: 23 },
      { ...base, buildingHeight: 19 },
      { ...base, physicalClearance: 1.6 },
      { ...base, soilResistivity: 181 },
    ]
    const original = solverInputsKey(base)
    for (const variant of variants) {
      expect(solverInputsKey(variant)).not.toBe(original)
    }
  })

  it('keeps numeric inputs in a fixed order so renames cannot mask a change', () => {
    // Reordering the fields in the record must not change the key; the key is
    // defined by the array order inside solverInputsKey, not object order.
    const reordered: SolverInputs = {
      soilResistivity: base.soilResistivity,
      physicalClearance: base.physicalClearance,
      buildingHeight: base.buildingHeight,
      buildingWidth: base.buildingWidth,
      buildingLength: base.buildingLength,
      lpsClass: base.lpsClass,
    }
    expect(solverInputsKey(reordered)).toBe(solverInputsKey(base))
  })
})
