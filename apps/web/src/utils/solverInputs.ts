/**
 * Inputs consumed by the "Compute All Solvers" pipeline (D-036).
 *
 * Results displayed in the GUI are only valid for the exact input set that
 * produced them, so every run records the inputs it used and any later edit
 * marks those results stale until the user recomputes.
 */

import type { LpsClass } from './lpsDisplay'

export interface SolverInputs {
  lpsClass: LpsClass
  buildingLength: number
  buildingWidth: number
  buildingHeight: number
  physicalClearance: number
  soilResistivity: number
}

/**
 * Stable comparison key for an input set. Two records describe the same run
 * only when every solver-visible field matches.
 */
export function solverInputsKey(inputs: SolverInputs): string {
  return JSON.stringify([
    inputs.lpsClass,
    inputs.buildingLength,
    inputs.buildingWidth,
    inputs.buildingHeight,
    inputs.physicalClearance,
    inputs.soilResistivity,
  ])
}
