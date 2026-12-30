import ProjectWizard from './components/ProjectWizard'
import HelpManual from './components/HelpManual'
import {
  AegisProjectFile,
  exportProjectToFile,
  loadProjectFromFile,
  saveProjectToLocalStorage,
} from './utils/projectStorage'
import {
  isLpsClass,
  LPS_CLASS_PARAMETERS,
  separationVerdict,
  type LpsClass,
} from './utils/lpsDisplay'
import { solverInputsKey, type SolverInputs } from './utils/solverInputs'
import { lazy, Suspense, useMemo, useRef, useState } from 'react'
import calcPresets from './calculationPresets.json'

const ThreeDScene = lazy(() => import('./components/ThreeDScene'))

export default function App() {
  // Navigation & Workspace Tabs
  const [activeTab, setActiveTab] = useState<'3d' | '2d' | 'separation' | 'nodal' | 'earthing' | 'uq' | 'risk' | 'reports' | 'calculations'>('3d')

  // Engineering Parameters
  const [lpsClass, setLpsClass] = useState<LpsClass>('I')
  const [buildingLength, setBuildingLength] = useState(30)
  const [buildingWidth, setBuildingWidth] = useState(20)
  const [buildingHeight, setBuildingHeight] = useState(15)
  const [physicalClearance, setPhysicalClearance] = useState(1.1)
  // Dialog Modals State
  const [isWizardOpen, setIsWizardOpen] = useState(false)
  const [isHelpOpen, setIsHelpOpen] = useState(false)
  const [projectName, setProjectName] = useState('Substation Facility Alpha')

  const [soilResistivity, setSoilResistivity] = useState(100.0)

  // 3D Viewport Controls & Layer States
  const [cameraView, setCameraView] = useState<'iso' | 'top' | 'front' | 'side'>('iso')
  const [showBuilding, setShowBuilding] = useState(true)
  const [showMeshGrid, setShowMeshGrid] = useState(true)
  const [showRods, setShowRods] = useState(true)
  const [showDownConductors, setShowDownConductors] = useState(true)
  const [showSpherePenetration, setShowSpherePenetration] = useState(true)
  const [showCurrentHeatmap, setShowCurrentHeatmap] = useState(true)
  const [showEquipment] = useState(true)

  // Calculation Results
  const [calcResult, setCalcResult] = useState<any>(null)
  const [nodalResult, setNodalResult] = useState<any>(null)
  const [earthingResult, setEarthingResult] = useState<any>(null)
  const [uqResult, setUqResult] = useState<any>(null)
  const [exportError, setExportError] = useState<string | null>(null)
  const [uqError, setUqError] = useState<string | null>(null)
  const [sepError, setSepError] = useState<string | null>(null)
  const [nodalError, setNodalError] = useState<string | null>(null)
  const [earthError, setEarthError] = useState<string | null>(null)
  const solverError = [sepError, nodalError, earthError].filter(Boolean).join('  •  ') || null
  // D-036: inputs of the most recent completed solver run; a later edit makes
  // the displayed results stale until the user recomputes.
  const [lastRunInputs, setLastRunInputs] = useState<SolverInputs | null>(null)
  const runSeqRef = useRef(0)

  // D-016: generic runner for API endpoints not otherwise exposed in the GUI
  const [calcPresetId, setCalcPresetId] = useState<string>(calcPresets.presets[0].id)
  const [calcPayloadText, setCalcPayloadText] = useState<string>(
    JSON.stringify(
      'payload' in calcPresets.presets[0] ? calcPresets.presets[0].payload : {},
      null,
      2,
    ),
  )
  const [calcRunning, setCalcRunning] = useState(false)
  const [calcRunError, setCalcRunError] = useState<string | null>(null)
  const [calcRunResult, setCalcRunResult] = useState<string | null>(null)

  // IEC 62305-3:2024 Table 11 (ki) and Table 2 (rolling sphere radius) per class
  const { ki: kiForClass, sphereRadiusM: sphereRadius } = LPS_CLASS_PARAMETERS[lpsClass]
  const verdict = calcResult ? separationVerdict(calcResult) : null

  // D-036: results are valid only for the inputs that produced them.
  const currentInputs: SolverInputs = {
    lpsClass,
    buildingLength,
    buildingWidth,
    buildingHeight,
    physicalClearance,
    soilResistivity,
  }
  const hasResults = Boolean(calcResult || nodalResult || earthingResult || uqResult)
  const resultsStale =
    hasResults &&
    lastRunInputs !== null &&
    solverInputsKey(currentInputs) !== solverInputsKey(lastRunInputs)

  const rodHeight = 3.0
  const rods = useMemo(() => [
    { id: 'rod-1', x: -buildingLength / 3, y: buildingHeight, z: -buildingWidth / 3 },
    { id: 'rod-2', x: buildingLength / 3, y: buildingHeight, z: -buildingWidth / 3 },
    { id: 'rod-3', x: buildingLength / 3, y: buildingHeight, z: buildingWidth / 3 },
    { id: 'rod-4', x: -buildingLength / 3, y: buildingHeight, z: buildingWidth / 3 },
    { id: 'rod-center', x: 0, y: buildingHeight, z: 0 },
  ], [buildingLength, buildingWidth, buildingHeight])

  const downConductors = useMemo(() => [
    { id: 'dc-1', x: -buildingLength / 2, z: -buildingWidth / 2 },
    { id: 'dc-2', x: buildingLength / 2, z: -buildingWidth / 2 },
    { id: 'dc-3', x: buildingLength / 2, z: buildingWidth / 2 },
    { id: 'dc-4', x: -buildingLength / 2, z: buildingWidth / 2 },
  ], [buildingLength, buildingWidth])

  const targetEquipment = {
    x: 4.0,
    y: buildingHeight + 1.2,
    z: 3.0,
    size: [2.5, 2.0, 2.0] as [number, number, number]
  }

  const getCameraPos = (): [number, number, number] => {
    switch (cameraView) {
      case 'top': return [0, buildingHeight + 50, 0.001]
      case 'front': return [0, buildingHeight / 2, buildingWidth + 40]
      case 'side': return [buildingLength + 40, buildingHeight / 2, 0]
      default: return [35, buildingHeight + 25, 35]
    }
  }

  // D-036: `inputs` lets the wizard pass its freshly collected values — this
  // callback's closure still sees the previous render's state. The header
  // button omits it and therefore uses the current render's inputs. Results
  // are applied only while this run is still the newest, and lastRunInputs is
  // recorded only after every solver has settled, so displayed results can
  // always be traced to one exact input set.
  const runAllCalculations = async (inputs?: SolverInputs) => {
    const p: SolverInputs = inputs ?? currentInputs
    const runId = ++runSeqRef.current
    const superseded = () => runId !== runSeqRef.current
    // Derived from p so the payload never mixes previous-project geometry
    // (targetEquipment / downConductors come from component state).
    const runTarget = { x: 4.0, z: 3.0 }
    const runDowns = [
      { id: 'dc-1', x: -p.buildingLength / 2, z: -p.buildingWidth / 2 },
      { id: 'dc-2', x: p.buildingLength / 2, z: -p.buildingWidth / 2 },
      { id: 'dc-3', x: p.buildingLength / 2, z: p.buildingWidth / 2 },
      { id: 'dc-4', x: -p.buildingLength / 2, z: p.buildingWidth / 2 },
    ]
    try {
      // 1. Separation Distance
      const sepPayload = {
        name: `Facility L${p.lpsClass}`,
        lps_class: p.lpsClass,
        building: { length_m: p.buildingLength, width_m: p.buildingWidth, height_m: p.buildingHeight, roof_type: "flat" },
        nodes: [{ id: "n1", x: 0, y: 0, z: p.buildingHeight, node_type: "air_termination" }],
        segments: [],
        separation_points: [{
          id: "sp-hvac",
          name: "Rooftop HVAC Unit",
          x: runTarget.x, y: runTarget.z, z: p.buildingHeight,
          associated_node_id: "n1",
          insulation_medium: "air",
          physical_distance_m: p.physicalClearance
        }]
      }
      const sepRes = await fetch('/api/v1/calculations/separation-distance', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(sepPayload)
      })
      const sepData = await sepRes.json()
      if (superseded()) return
      if (!sepRes.ok || !Array.isArray(sepData) || sepData.length === 0) {
        setCalcResult(null)
        setSepError(`Separation calculation failed: ${typeof sepData?.detail === 'string' ? sepData.detail : JSON.stringify(sepData?.detail ?? sepData)}`)
      } else {
        setSepError(null)
        setCalcResult(sepData[0])
      }

      // 2. Nodal Current Sharing
      const nodalRes = await fetch('/api/v1/calculations/nodal-kc', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          nodes: [
            { id: "c1", x: runDowns[0].x, y: runDowns[0].z, z: p.buildingHeight, node_type: "conductor" },
            { id: "c2", x: runDowns[1].x, y: runDowns[1].z, z: p.buildingHeight, node_type: "conductor" },
            { id: "e1", x: runDowns[0].x, y: runDowns[0].z, z: 0, node_type: "earth_point" },
            { id: "e2", x: runDowns[1].x, y: runDowns[1].z, z: 0, node_type: "earth_point" }
          ],
          segments: [
            // D-020: cross_section_mm2/resistivity_ohm_m are required segment
            // properties (Cu 50 mm2 per IEC 62305-3:2024 Table 7).
            {"id": "seg-dc1", "start_node_id": "c1", "end_node_id": "e1", "cross_section_mm2": 50.0, "resistivity_ohm_m": 1.78e-8},
            {"id": "seg-dc2", "start_node_id": "c2", "end_node_id": "e2", "cross_section_mm2": 50.0, "resistivity_ohm_m": 1.78e-8},
            // D-020: the two down-conductors must be interconnected (roof
            // conductor + earth ring); unconnected branches form a singular
            // admittance matrix and the solver fails closed.
            {"id": "seg-roof", "start_node_id": "c1", "end_node_id": "c2", "cross_section_mm2": 50.0, "resistivity_ohm_m": 1.78e-8},
            {"id": "seg-earth", "start_node_id": "e1", "end_node_id": "e2", "cross_section_mm2": 50.0, "resistivity_ohm_m": 1.78e-8}
          ],
          injection_node: "c1",
          earth_nodes: ["e1", "e2"],
          // D-020: total_injection_current_a is required; use the IEC 62305-1:2024
          // Table 3 first-positive peak current for the selected LPS class [A].
          total_injection_current_a: p.lpsClass === 'I' ? 200000 : p.lpsClass === 'II' ? 150000 : 100000
        })
      })
      const nData = await nodalRes.json()
      if (superseded()) return
      if (!nodalRes.ok) {
        setNodalResult(null)
        setNodalError(`Nodal kc calculation failed: ${typeof nData?.detail === 'string' ? nData.detail : JSON.stringify(nData?.detail ?? nData)}`)
      } else {
        setNodalError(null)
        setNodalResult(nData)
      }

      // 3. Earthing Analysis (Dwight Ring)
      const earthRes = await fetch('/api/v1/calculations/earthing', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          lps_class: p.lpsClass,
          soil: { is_two_layer: false, rho_upper_ohm_m: p.soilResistivity },
          electrode_type: "type_b_ring",
          // D-020: conductor_diameter_m is required; 10 mm ring conductor is the
          // default input (project earthing design may override).
          conductor_diameter_m: 0.01,
          ring_radius_m: Math.min(p.buildingLength, p.buildingWidth) / 2
        })
      })
      const eData = await earthRes.json()
      if (superseded()) return
      if (!earthRes.ok) {
        setEarthingResult(null)
        setEarthError(`Earthing calculation failed: ${typeof eData?.detail === 'string' ? eData.detail : JSON.stringify(eData?.detail ?? eData)}`)
      } else {
        setEarthError(null)
        setEarthingResult(eData)
      }

      // 4. Uncertainty Quantification (UQ Monte Carlo)
      const uqRes = await fetch('/api/v1/calculations/uq-monte-carlo', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          num_samples: 1500,
          lps_class: p.lpsClass,
          target_clearance_d_m: p.physicalClearance,
          nominal_path_length_m: p.buildingHeight,
          nominal_soil_rho_ohm_m: p.soilResistivity,
          // D-020: ring_radius_m is required by UQSimulationConfig; derive the
          // inscribed earthing-ring radius from the building footprint.
          ring_radius_m: Math.min(p.buildingLength, p.buildingWidth) / 2
        })
      })
      const uData = await uqRes.json()
      if (superseded()) return
      if (!uqRes.ok) {
        setUqError(typeof uData?.detail === 'string' ? uData.detail : JSON.stringify(uData?.detail ?? uData))
        setUqResult(null)
        setLastRunInputs(p)
        return
      }
      setUqError(null)
      setUqResult(uData)
      // Every solver settled for p: the displayed results now match it.
      setLastRunInputs(p)
    } catch (err: any) {
      // D-016: failures must be visible to the user, not only the console.
      if (superseded()) return
      console.error("Calculation execution failed:", err)
      setUqError(`UQ calculation failed: ${err?.message || 'network error'}`)
      setUqResult(null)
      // Deliberately NOT setLastRunInputs(p): a throw can leave results from
      // an earlier run on screen, so p cannot be claimed as their input set.
    }
  }

  const downloadDocxReport = async () => {
    const payload = {
      name: `AegisLPS Engineering Project - Class ${lpsClass}`,
      lps_class: lpsClass,
      building: { length_m: buildingLength, width_m: buildingWidth, height_m: buildingHeight, roof_type: "flat" },
      nodes: [{ id: "n1", x: 0, y: 0, z: buildingHeight, node_type: "air_termination" }],
      segments: [],
      separation_points: [{
        id: "sp-hvac",
        name: "Rooftop HVAC Unit",
        x: targetEquipment.x,
        y: targetEquipment.z,
        z: buildingHeight,
        associated_node_id: "n1",
        insulation_medium: "air",
        physical_distance_m: physicalClearance
      }]
    }

    try {
      const res = await fetch('/api/v1/reports/docx', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      })
      if (!res.ok) {
        let detail = `HTTP ${res.status}`
        try {
          const errJson = await res.json()
          if (errJson?.detail) detail = typeof errJson.detail === 'string' ? errJson.detail : JSON.stringify(errJson.detail)
        } catch { /* non-JSON body */ }
        setExportError(`DOCX report failed: ${detail}`)
        return
      }
      const blob = await res.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `AegisLPS_Formal_Report_Class_${lpsClass}.docx`
      a.click()
      setExportError(null)
    } catch (e: any) {
      // D-016: surface the failure instead of a console-only catch.
      console.error("DOCX download error:", e)
      setExportError(`DOCX report failed: ${e?.message || 'network error'}`)
    }
  }

  const downloadPdfReport = async () => {
    const payload = {
      name: `AegisLPS Engineering Project - Class ${lpsClass}`,
      lps_class: lpsClass,
      building: { length_m: buildingLength, width_m: buildingWidth, height_m: buildingHeight, roof_type: "flat" },
      nodes: [{ id: "n1", x: 0, y: 0, z: buildingHeight, node_type: "air_termination" }],
      segments: [],
      separation_points: [{
        id: "sp-hvac",
        name: "Rooftop HVAC Unit",
        x: targetEquipment.x,
        y: targetEquipment.z,
        z: buildingHeight,
        associated_node_id: "n1",
        insulation_medium: "air",
        physical_distance_m: physicalClearance
      }]
    }

    try {
      const res = await fetch('/api/v1/reports/pdf', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      })
      if (!res.ok) {
        let detail = `HTTP ${res.status}`
        try {
          const errJson = await res.json()
          if (errJson?.detail) detail = typeof errJson.detail === 'string' ? errJson.detail : JSON.stringify(errJson.detail)
        } catch { /* non-JSON body */ }
        setExportError(`PDF report failed: ${detail}`)
        return
      }
      const blob = await res.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `AegisLPS_Report_Class_${lpsClass}.pdf`
      a.click()
      setExportError(null)
    } catch (e: any) {
      // D-016: surface the failure instead of a console-only catch.
      console.error("PDF download error:", e)
      setExportError(`PDF report failed: ${e?.message || 'network error'}`)
    }
  }

  const buildCadExportPayload = (originMode: 'plan_corner' | 'centered') => {
    const offsetX = originMode === 'plan_corner' ? buildingLength / 2 : 0
    const offsetY = originMode === 'plan_corner' ? buildingWidth / 2 : 0
    const airNodes = rods.map(rod => ({
      id: rod.id,
      x: rod.x + offsetX,
      y: rod.z + offsetY,
      z: buildingHeight,
      node_type: 'air_termination'
    }))
    const downNodes = downConductors.map(dc => ({
      id: dc.id,
      x: dc.x + offsetX,
      y: dc.z + offsetY,
      z: buildingHeight,
      node_type: 'down_conductor'
    }))
    const ringSegments = downConductors.map((dc, idx) => ({
      id: `seg-ring-${idx + 1}`,
      start_node_id: dc.id,
      end_node_id: downConductors[(idx + 1) % downConductors.length].id,
      material: 'copper',
      cross_section_mm2: 50.0
    }))

    return {
      name: projectName || `AegisLPS Engineering Project - Class ${lpsClass}`,
      lps_class: lpsClass,
      building: {
        length_m: buildingLength,
        width_m: buildingWidth,
        height_m: buildingHeight,
        roof_type: 'flat'
      },
      nodes: [...airNodes, ...downNodes],
      segments: ringSegments,
      separation_points: [{
        id: 'sp-hvac',
        name: 'Rooftop HVAC Unit',
        x: targetEquipment.x + offsetX,
        y: targetEquipment.z + offsetY,
        z: buildingHeight,
        associated_node_id: airNodes[airNodes.length - 1]?.id || 'rod-center',
        insulation_medium: 'air',
        physical_distance_m: physicalClearance
      }]
    }
  }

  const downloadCadAsset = async (
    endpoint: '/api/v1/exports/dxf' | '/api/v1/exports/gltf',
    filename: string,
    originMode: 'plan_corner' | 'centered',
    formatLabel: 'DXF' | 'glTF'
  ) => {
    setExportError(null)
    const payload = buildCadExportPayload(originMode)
    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      })
      if (!res.ok) {
        let detail = `HTTP ${res.status}`
        try {
          const errJson = await res.json()
          if (errJson?.detail) {
            detail = typeof errJson.detail === 'string' ? errJson.detail : JSON.stringify(errJson.detail)
          }
        } catch {
          // Non-JSON error body; keep HTTP status summary
        }
        setExportError(`${formatLabel} export failed: ${detail}`)
        return
      }
      const blob = await res.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = filename
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      window.URL.revokeObjectURL(url)
    } catch (err: any) {
      setExportError(`${formatLabel} export network error: ${err?.message || 'Unable to reach export endpoint.'}`)
    }
  }

  const downloadDxfPlan = () =>
    downloadCadAsset(
      '/api/v1/exports/dxf',
      `AegisLPS_2D_Plan_Class_${lpsClass}.dxf`,
      'plan_corner',
      'DXF'
    )

  const downloadGltfScene = () =>
    downloadCadAsset(
      '/api/v1/exports/gltf',
      `AegisLPS_3D_Scene_Class_${lpsClass}.gltf`,
      'centered',
      'glTF'
    )


  return (
    <div style={{ display: 'flex', flexDirection: 'column', width: '100vw', height: '100vh', background: '#0a0f1d', color: '#f1f5f9', fontFamily: 'Inter, system-ui, sans-serif' }}>
      {/* Top Professional Header & Workspace Nav */}
      <header style={{ height: '54px', borderBottom: '1px solid #1e293b', display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0 20px', background: '#0d1527' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <span style={{ fontSize: '18px', fontWeight: 800, color: '#38bdf8', letterSpacing: '-0.03em' }}>AegisLPS</span>
          <span style={{ fontSize: '11px', color: '#94a3b8', borderLeft: '1px solid #334155', paddingLeft: '12px' }}>
            IEC 62305:2024 Engineering Suite
          </span>
          <span style={{ background: '#0369a1', color: '#fff', fontSize: '10px', padding: '2px 8px', borderRadius: '10px', fontWeight: 700 }}>v1.0.0-alpha.1</span>
        </div>

        {/* Workspace Mode Tabs */}
        <div style={{ display: 'flex', gap: '4px' }}>
          {[
            { id: '3d', label: '3D Modeller' },
            { id: '2d', label: '2D CAD Plan' },
            { id: 'separation', label: 'Separation (s)' },
            { id: 'nodal', label: 'Nodal (kc)' },
            { id: 'earthing', label: 'Earthing & Potentials' },
            { id: 'uq', label: 'UQ & Sensitivity' },
            { id: 'calculations', label: 'Calculations (API)' },
            { id: 'reports', label: 'Reports & Export' }
          ].map(tab => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              style={{
                padding: '7px 14px',
                borderRadius: '6px',
                border: 'none',
                background: activeTab === tab.id ? '#0284c7' : 'transparent',
                color: activeTab === tab.id ? '#fff' : '#94a3b8',
                fontWeight: 600,
                fontSize: '12px',
                cursor: 'pointer'
              }}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Project I/O and Guided Actions */}
        <div style={{ display: 'flex', gap: '8px' }}>
          <button
            onClick={() => setIsWizardOpen(true)}
            style={{ padding: '6px 12px', background: '#059669', color: '#fff', border: 'none', borderRadius: '6px', fontWeight: 600, fontSize: '11px', cursor: 'pointer' }}
          >
            + New Project Wizard
          </button>
          <label style={{ padding: '6px 12px', background: '#334155', color: '#fff', border: 'none', borderRadius: '6px', fontWeight: 600, fontSize: '11px', cursor: 'pointer', display: 'flex', alignItems: 'center' }}>
            Open Project (.lps)
            <input
              type="file"
              accept=".lps,.json"
              style={{ display: 'none' }}
              onChange={async (e) => {
                const file = e.target.files?.[0]
                if (file) {
                  try {
                    const loaded = await loadProjectFromFile(file)
                    if (!isLpsClass(loaded.lps_class)) {
                      throw new Error(`Unknown LPS class "${loaded.lps_class}" in project file.`)
                    }
                    setProjectName(loaded.name)
                    setLpsClass(loaded.lps_class)
                    setBuildingLength(loaded.building.length_m)
                    setBuildingWidth(loaded.building.width_m)
                    setBuildingHeight(loaded.building.height_m)
                    setSoilResistivity(loaded.soil_resistivity_ohm_m)
                    setPhysicalClearance(loaded.physical_clearance_m)
                    alert(`Loaded project: ${loaded.name}`)
                  } catch (err: any) {
                    alert(`Error opening project: ${err.message}`)
                  }
                }
              }}
            />
          </label>
          <button
            onClick={() => {
              const projData: AegisProjectFile = {
                schema_version: "1.0.0",
                application_version: "1.0.0-alpha.1",
                standards_baseline: "IEC 62305:2024 Suite",
                project_id: "aegis-proj-uuid-1",
                name: projectName,
                lps_class: lpsClass,
                building: { length_m: buildingLength, width_m: buildingWidth, height_m: buildingHeight, roof_type: "flat" },
                soil_resistivity_ohm_m: soilResistivity,
                physical_clearance_m: physicalClearance,
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString()
              }
              exportProjectToFile(projData)
              saveProjectToLocalStorage(projData)
            }}
            style={{ padding: '6px 12px', background: '#334155', color: '#fff', border: 'none', borderRadius: '6px', fontWeight: 600, fontSize: '11px', cursor: 'pointer' }}
          >
            Save Project (.lps)
          </button>
          <a
            href="/help.html"
            target="_blank"
            rel="noopener noreferrer"
            title="Open the complete HTML help & engineering reference guideline"
            aria-label="Open help guideline"
            data-testid="help-icon"
            style={{ width: '30px', height: '30px', borderRadius: '50%', border: '2px solid #38bdf8', color: '#38bdf8', background: 'transparent', fontWeight: 800, fontSize: '15px', display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', textDecoration: 'none', flexShrink: 0 }}
          >
            ?
          </a>
          <button
            onClick={() => setIsHelpOpen(true)}
            style={{ padding: '6px 12px', background: '#475569', color: '#38bdf8', border: 'none', borderRadius: '6px', fontWeight: 700, fontSize: '11px', cursor: 'pointer' }}
          >
            Standards & Help (?)
          </button>
        </div>
        <button
          onClick={() => { void runAllCalculations() }}
          style={{
            padding: '8px 16px',
            background: '#2563eb',
            color: '#fff',
            border: 'none',
            borderRadius: '6px',
            fontWeight: 700,
            fontSize: '12px',
            cursor: 'pointer'
          }}
        >
          Compute All Solvers
        </button>
      </header>

      {solverError && (
        <div style={{ padding: '8px 20px', background: 'rgba(239, 68, 68, 0.15)', borderBottom: '1px solid #ef4444', color: '#f87171', fontSize: '12px' }}>
          {solverError}
        </div>
      )}

      {/* D-036: results on screen belong to an earlier input set. */}
      {resultsStale && (
        <div
          role="status"
          data-testid="stale-results-banner"
          style={{ padding: '8px 20px', background: 'rgba(245, 158, 11, 0.15)', borderBottom: '1px solid #f59e0b', color: '#fbbf24', fontSize: '12px' }}
        >
          Inputs changed since the last solver run — displayed results may not match the current inputs. Press "Compute All Solvers" to refresh.
        </div>
      )}

      {/* Main Workspace Body */}
      <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
        {/* Left Side Parameters Inspector */}
        <aside style={{ width: '380px', background: '#0d1527', borderRight: '1px solid #1e293b', padding: '20px', overflowY: 'auto' }}>
          <h3 style={{ fontSize: '13px', textTransform: 'uppercase', color: '#38bdf8', letterSpacing: '0.05em', marginTop: 0 }}>
            Project Engineering Parameters
          </h3>

          <div style={{ marginBottom: '14px' }}>
            <label style={{ display: 'block', fontSize: '12px', color: '#94a3b8', marginBottom: '4px' }}>LPS Protection Class:</label>
            <select value={lpsClass} onChange={e => setLpsClass(e.target.value as LpsClass)} style={{ width: '100%', padding: '8px', borderRadius: '4px', background: '#1e293b', color: '#fff', border: '1px solid #334155', fontSize: '13px' }}>
              <option value="I">Class I (ki = 0.08, R = 20m)</option>
              <option value="II">Class II (ki = 0.06, R = 30m)</option>
              <option value="III">Class III (ki = 0.04, R = 45m)</option>
              <option value="IV">Class IV (ki = 0.04, R = 60m)</option>
            </select>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px', marginBottom: '14px' }}>
            <div>
              <label style={{ display: 'block', fontSize: '12px', color: '#94a3b8', marginBottom: '4px' }}>Length L (m):</label>
              <input type="number" value={buildingLength} onChange={e => setBuildingLength(parseFloat(e.target.value))} style={{ width: '100%', padding: '8px', borderRadius: '4px', background: '#1e293b', color: '#fff', border: '1px solid #334155', fontSize: '13px' }} />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: '12px', color: '#94a3b8', marginBottom: '4px' }}>Width W (m):</label>
              <input type="number" value={buildingWidth} onChange={e => setBuildingWidth(parseFloat(e.target.value))} style={{ width: '100%', padding: '8px', borderRadius: '4px', background: '#1e293b', color: '#fff', border: '1px solid #334155', fontSize: '13px' }} />
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px', marginBottom: '14px' }}>
            <div>
              <label style={{ display: 'block', fontSize: '12px', color: '#94a3b8', marginBottom: '4px' }}>Height H (m):</label>
              <input type="number" value={buildingHeight} onChange={e => setBuildingHeight(parseFloat(e.target.value))} style={{ width: '100%', padding: '8px', borderRadius: '4px', background: '#1e293b', color: '#fff', border: '1px solid #334155', fontSize: '13px' }} />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: '12px', color: '#94a3b8', marginBottom: '4px' }}>Air Clearance (m):</label>
              <input type="number" step="0.1" value={physicalClearance} onChange={e => setPhysicalClearance(parseFloat(e.target.value))} style={{ width: '100%', padding: '8px', borderRadius: '4px', background: '#1e293b', color: '#fff', border: '1px solid #334155', fontSize: '13px' }} />
            </div>
          </div>

          <div style={{ marginBottom: '18px' }}>
            <label style={{ display: 'block', fontSize: '12px', color: '#94a3b8', marginBottom: '4px' }}>Soil Resistivity (ohm.m):</label>
            <input type="number" value={soilResistivity} onChange={e => setSoilResistivity(parseFloat(e.target.value))} style={{ width: '100%', padding: '8px', borderRadius: '4px', background: '#1e293b', color: '#fff', border: '1px solid #334155', fontSize: '13px' }} />
          </div>

          {/* 3D Camera & Layer Controls */}
          {activeTab === '3d' && (
            <div style={{ background: '#1e293b', padding: '12px', borderRadius: '6px', marginBottom: '16px' }}>
              <span style={{ fontSize: '11px', fontWeight: 700, color: '#94a3b8', display: 'block', marginBottom: '8px', textTransform: 'uppercase' }}>Camera Presets:</span>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '4px', marginBottom: '12px' }}>
                {(['iso', 'top', 'front', 'side'] as const).map(view => (
                  <button
                    key={view}
                    onClick={() => setCameraView(view)}
                    style={{
                      padding: '5px 0',
                      background: cameraView === view ? '#0284c7' : '#334155',
                      color: '#fff',
                      border: 'none',
                      borderRadius: '4px',
                      fontWeight: 600,
                      fontSize: '10px',
                      cursor: 'pointer',
                      textTransform: 'uppercase'
                    }}
                  >
                    {view}
                  </button>
                ))}
              </div>

              <span style={{ fontSize: '11px', fontWeight: 700, color: '#94a3b8', display: 'block', marginBottom: '6px', textTransform: 'uppercase' }}>Layers:</span>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '11px' }}>
                <label><input type="checkbox" checked={showBuilding} onChange={e => setShowBuilding(e.target.checked)} /> Structure</label>
                <label><input type="checkbox" checked={showMeshGrid} onChange={e => setShowMeshGrid(e.target.checked)} /> Mesh Grid</label>
                <label><input type="checkbox" checked={showRods} onChange={e => setShowRods(e.target.checked)} /> Air Terminations</label>
                <label><input type="checkbox" checked={showDownConductors} onChange={e => setShowDownConductors(e.target.checked)} /> Down Conductors</label>
                <label><input type="checkbox" checked={showSpherePenetration} onChange={e => setShowSpherePenetration(e.target.checked)} /> Sphere Envelope</label>
                <label><input type="checkbox" checked={showCurrentHeatmap} onChange={e => setShowCurrentHeatmap(e.target.checked)} /> Current (kc) Map</label>
              </div>
            </div>
          )}

          {/* Quick Result Badge */}
          {calcResult && verdict && (
            <div style={{ padding: '12px', borderRadius: '6px', background: `${verdict.color}26`, border: `1px solid ${verdict.color}` }}>
              <span style={{ fontSize: '12px', fontWeight: 700, color: verdict.color }}>
                SEPARATION: {verdict.label} ({verdict.detail}){resultsStale ? ' — STALE (inputs changed)' : ''}
              </span>
              <div style={{ fontSize: '11px', marginTop: '4px' }}>Req: {calcResult.required_distance_s_m.toFixed(3)}m | Margin: {calcResult.safety_margin_m.toFixed(3)}m</div>
            </div>
          )}
        </aside>

        {/* Center Dynamic Workspace Area */}
        <main style={{ flex: 1, position: 'relative', overflow: 'hidden' }}>
          {activeTab === '3d' && (
            <Suspense
              fallback={
                <div
                  role="status"
                  style={{
                    height: '100%',
                    width: '100%',
                    display: 'grid',
                    placeItems: 'center',
                    color: '#94a3b8',
                  }}
                >
                  Loading 3D view…
                </div>
              }
            >
              <ThreeDScene
                cameraPosition={getCameraPos()}
                buildingLength={buildingLength}
                buildingWidth={buildingWidth}
                buildingHeight={buildingHeight}
                showBuilding={showBuilding}
                showMeshGrid={showMeshGrid}
                showRods={showRods}
                showDownConductors={showDownConductors}
                showSpherePenetration={showSpherePenetration}
                showCurrentHeatmap={showCurrentHeatmap}
                showEquipment={showEquipment}
                rods={rods}
                downConductors={downConductors}
                rodHeight={rodHeight}
                sphereRadius={sphereRadius}
                targetEquipment={targetEquipment}
                calcResult={calcResult}
              />
            </Suspense>
          )}

          {/* 2D CAD Plan View */}
          {activeTab === '2d' && (
            <div style={{ padding: '30px', height: '100%', overflowY: 'auto' }}>
              <h2 style={{ fontSize: '18px', color: '#38bdf8', marginTop: 0 }}>2D Technical CAD Layout (Plan View)</h2>
              <p style={{ fontSize: '12px', color: '#94a3b8' }}>Top-down orthographic representation with coordinate grid and conductors</p>
              
              <div style={{ width: '560px', height: '380px', border: '1px solid #334155', position: 'relative', background: '#070b14', borderRadius: '8px', margin: '20px 0' }}>
                {/* Building Perimeter */}
                <div style={{ position: 'absolute', left: '80px', top: '60px', width: '400px', height: '260px', border: '2px solid #eab308' }}>
                  <span style={{ position: 'absolute', top: '-18px', left: '10px', fontSize: '10px', color: '#eab308' }}>Roof Ring Conductor</span>
                  {/* Down Conductors at 4 corners */}
                  <div style={{ position: 'absolute', top: '-5px', left: '-5px', width: '10px', height: '10px', borderRadius: '50%', background: '#38bdf8' }} title="Down Conductor 1" />
                  <div style={{ position: 'absolute', top: '-5px', right: '-5px', width: '10px', height: '10px', borderRadius: '50%', background: '#38bdf8' }} title="Down Conductor 2" />
                  <div style={{ position: 'absolute', bottom: '-5px', right: '-5px', width: '10px', height: '10px', borderRadius: '50%', background: '#38bdf8' }} title="Down Conductor 3" />
                  <div style={{ position: 'absolute', bottom: '-5px', left: '-5px', width: '10px', height: '10px', borderRadius: '50%', background: '#38bdf8' }} title="Down Conductor 4" />
                  
                  {/* Rooftop HVAC Target */}
                  <div style={{ position: 'absolute', left: '160px', top: '100px', width: '40px', height: '40px', background: '#475569', border: '1px dashed #ef4444' }}>
                    <span style={{ fontSize: '9px', color: '#fff', padding: '2px' }}>HVAC</span>
                  </div>
                </div>
              </div>
            </div>
          )}

                    {/* Reports & Audit Export Workspace Tab */}
          {activeTab === 'reports' && (
            <div style={{ padding: '30px', height: '100%', overflowY: 'auto' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '16px' }}>
                <div>
                  <h2 style={{ fontSize: '20px', color: '#38bdf8', margin: 0 }}>Formal Engineering Report & Export Center</h2>
                  <p style={{ fontSize: '12px', color: '#94a3b8', margin: '4px 0 0 0' }}>
                    Generate auditable DOCX Word documentation, formal PDF reports, 2D CAD DXF drawings, and 3D glTF models.
                  </p>
                </div>
              </div>

              {exportError && (
                <div
                  role="alert"
                  style={{
                    background: 'rgba(239, 68, 68, 0.15)',
                    border: '1px solid #ef4444',
                    color: '#fca5a5',
                    padding: '12px 16px',
                    borderRadius: '6px',
                    fontSize: '12px',
                    marginBottom: '16px'
                  }}
                >
                  {exportError}
                </div>
              )}

              {/* Action Cards */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '16px', margin: '24px 0' }}>
                <div style={{ background: '#1e293b', padding: '20px', borderRadius: '8px', border: '1px solid #334155' }}>
                  <div style={{ fontSize: '13px', fontWeight: 700, color: '#38bdf8', marginBottom: '6px' }}>Word Document (.docx)</div>
                  <p style={{ fontSize: '11px', color: '#94a3b8', margin: '0 0 16px 0' }}>
                    Full calculation traces, formulas, 2D/3D tables, BOM, and maintenance checklists in editable format.
                  </p>
                  <button onClick={downloadDocxReport} style={{ width: '100%', padding: '10px', background: '#0284c7', color: '#fff', border: 'none', borderRadius: '6px', fontWeight: 700, fontSize: '12px', cursor: 'pointer' }}>
                    Export DOCX Report
                  </button>
                </div>

                <div style={{ background: '#1e293b', padding: '20px', borderRadius: '8px', border: '1px solid #334155' }}>
                  <div style={{ fontSize: '13px', fontWeight: 700, color: '#f59e0b', marginBottom: '6px' }}>Audit PDF Report</div>
                  <p style={{ fontSize: '11px', color: '#94a3b8', margin: '0 0 16px 0' }}>
                    Vector formatted PDF calculation package with title blocks and verification status.
                  </p>
                  <button onClick={downloadPdfReport} style={{ width: '100%', padding: '10px', background: '#d97706', color: '#fff', border: 'none', borderRadius: '6px', fontWeight: 700, fontSize: '12px', cursor: 'pointer' }}>
                    Export PDF Report
                  </button>
                </div>

                <div style={{ background: '#1e293b', padding: '20px', borderRadius: '8px', border: '1px solid #334155' }}>
                  <div style={{ fontSize: '13px', fontWeight: 700, color: '#10b981', marginBottom: '6px' }}>2D CAD Drawing (.dxf)</div>
                  <p style={{ fontSize: '11px', color: '#94a3b8', margin: '0 0 16px 0' }}>
                    Layered AutoCAD compatible DXF plan with roof perimeter, conductor rings, and down conductors.
                  </p>
                  <button onClick={downloadDxfPlan} style={{ width: '100%', padding: '10px', background: '#059669', color: '#fff', border: 'none', borderRadius: '6px', fontWeight: 700, fontSize: '12px', cursor: 'pointer' }}>
                    Export DXF Plan
                  </button>
                </div>

                <div style={{ background: '#1e293b', padding: '20px', borderRadius: '8px', border: '1px solid #334155' }}>
                  <div style={{ fontSize: '13px', fontWeight: 700, color: '#a855f7', marginBottom: '6px' }}>3D BIM Model (.gltf)</div>
                  <p style={{ fontSize: '11px', color: '#94a3b8', margin: '0 0 16px 0' }}>
                    Standard glTF 2.0 3D scene containing building envelope, conductor paths, and air termination rods.
                  </p>
                  <button onClick={downloadGltfScene} style={{ width: '100%', padding: '10px', background: '#7c3aed', color: '#fff', border: 'none', borderRadius: '6px', fontWeight: 700, fontSize: '12px', cursor: 'pointer' }}>
                    Export glTF 3D
                  </button>
                </div>
              </div>

              {/* Report Preview Summary */}
              <div style={{ background: '#111827', padding: '20px', borderRadius: '8px', border: '1px solid #1e293b' }}>
                <h4 style={{ margin: '0 0 12px 0', fontSize: '14px', color: '#38bdf8' }}>Executive Report Snapshot Preview</h4>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px', fontSize: '12px', color: '#cbd5e1' }}>
                  <div>
                    <p><b>Facility:</b> {buildingLength}m x {buildingWidth}m x {buildingHeight}m</p>
                    <p><b>Target Baseline:</b> IEC 62305:2024 Parts 1-4</p>
                    <p><b>Protection Level:</b> Class {lpsClass} (ki={kiForClass} per IEC 62305-3:2024 Table 11, Sphere Radius R={sphereRadius}m per Table 2)</p>
                  </div>
                  <div>
                    <p><b>Separation Clearance:</b> {verdict ? `${verdict.label} (margin ${calcResult.safety_margin_m.toFixed(3)}m)` : 'Not yet computed'}</p>
                    <p><b>Earthing Resistance:</b> {earthingResult ? `${earthingResult.stationary_resistance_r_ohm} ohm (reported value; IEC 62305-3 sets no universal ohmic limit — compare to the project earthing design target)` : 'Not yet computed'}</p>
                    <p><b>SHA-256 HMAC Checksum:</b> {null /* D-014/D-016: never display a fabricated digest */}Not computed in the browser — generate the DOCX report to seal it with the server-side keyed HMAC (requires AEGISLPS_INTEGRITY_KEY)</p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* UQ (Uncertainty Quantification) Dashboard Tab */}
          {activeTab === 'uq' && (
            <div style={{ padding: '30px', height: '100%', overflowY: 'auto' }}>
              <h2 style={{ fontSize: '18px', color: '#38bdf8', marginTop: 0 }}>Uncertainty Quantification & Global Sensitivity Analysis</h2>
              <p style={{ fontSize: '12px', color: '#94a3b8' }}>
                Stochastic Monte Carlo simulation (1,500 samples) under geotechnical and parametric uncertainty
              </p>

              {uqError && (
                <div style={{ padding: '12px', borderRadius: '6px', background: 'rgba(239, 68, 68, 0.15)', border: '1px solid #ef4444', color: '#f87171', fontSize: '12px', marginBottom: '12px' }}>
                  {uqError}
                </div>
              )}

              {uqResult ? (
                <div>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '15px', margin: '20px 0' }}>
                    <div style={{ background: '#1e293b', padding: '15px', borderRadius: '8px' }}>
                      <span style={{ fontSize: '11px', color: '#94a3b8' }}>Median Required (P50)</span>
                      <div style={{ fontSize: '20px', fontWeight: 800, color: '#38bdf8' }}>{uqResult.p50_median_s_m} m</div>
                    </div>
                    <div style={{ background: '#1e293b', padding: '15px', borderRadius: '8px' }}>
                      <span style={{ fontSize: '11px', color: '#94a3b8' }}>P95 (95th percentile of the simulated distribution — not a confidence bound)</span>
                      <div style={{ fontSize: '20px', fontWeight: 800, color: '#f59e0b' }}>{uqResult.p95_s_m} m</div>
                    </div>
                    <div style={{ background: '#1e293b', padding: '15px', borderRadius: '8px' }}>
                      <span style={{ fontSize: '11px', color: '#94a3b8' }}>P99 (99th percentile of the simulated distribution)</span>
                      <div style={{ fontSize: '20px', fontWeight: 800, color: '#ef4444' }}>{uqResult.p99_s_m} m</div>
                    </div>
                    <div style={{ background: '#1e293b', padding: '15px', borderRadius: '8px' }}>
                      <span style={{ fontSize: '11px', color: '#94a3b8' }}>Probability of Violation</span>
                      <div style={{ fontSize: '20px', fontWeight: 800, color: uqResult.probability_of_violation_pct < 5 ? '#10b981' : '#ef4444' }}>
                        {uqResult.probability_of_violation_pct}%
                      </div>
                    </div>
                  </div>

                  {/* Sobol Sensitivity Indices Bar Display */}
                  <div style={{ background: '#1e293b', padding: '20px', borderRadius: '8px', marginBottom: '20px' }}>
                    <h4 style={{ margin: '0 0 14px 0', fontSize: '13px', color: '#e2e8f0' }}>Sobol First-Order Sensitivity Indices (S_i)</h4>
                    {Object.entries(uqResult.sobol_first_order_indices).map(([param, val]: any) => (
                      <div key={param} style={{ marginBottom: '10px' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', marginBottom: '4px' }}>
                          <span>{param}</span>
                          <span style={{ fontWeight: 700 }}>{(val * 100).toFixed(1)}%</span>
                        </div>
                        <div style={{ width: '100%', height: '8px', background: '#0f172a', borderRadius: '4px', overflow: 'hidden' }}>
                          <div style={{ width: `${val * 100}%`, height: '100%', background: '#38bdf8' }} />
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Engineering Insights */}
                  <div style={{ background: '#0f172a', padding: '16px', borderRadius: '8px', border: '1px solid #1e293b' }}>
                    <h4 style={{ margin: '0 0 8px 0', fontSize: '12px', color: '#38bdf8', textTransform: 'uppercase' }}>UQ Diagnostics & Insights:</h4>
                    {uqResult.engineering_insights.map((msg: string, i: number) => (
                      <p key={i} style={{ fontSize: '12px', color: '#cbd5e1', margin: '4px 0' }}>• {msg}</p>
                    ))}
                  </div>
                </div>
              ) : (
                <div style={{ padding: '40px', textAlign: 'center', color: '#64748b' }}>
                  Click "Compute All Solvers" in the header to run the stochastic UQ simulation.
                </div>
              )}
            </div>
          )}

          {/* Nodal Tab */}
          {activeTab === 'nodal' && (
            <div style={{ padding: '30px', height: '100%', overflowY: 'auto' }}>
              <h2 style={{ fontSize: '18px', color: '#38bdf8', marginTop: 0 }}>Nodal Current-Sharing & Branch Results</h2>
              {nodalResult ? (
                <div style={{ background: '#1e293b', padding: '20px', borderRadius: '8px', marginTop: '16px' }}>
                  <div>Status: <b>{nodalResult.converged ? 'CONVERGED' : 'WARNING'}</b></div>
                  <div>Balance Residual: <b>{nodalResult.conservation_residual_a || 0} A</b></div>
                  <pre style={{ background: '#0f172a', padding: '12px', borderRadius: '6px', fontSize: '12px', color: '#38bdf8', marginTop: '14px' }}>
                    {JSON.stringify(nodalResult.kc_factors, null, 2)}
                  </pre>
                </div>
              ) : (
                <div style={{ padding: '20px', color: '#94a3b8' }}>Run 'Compute All Solvers' to view nodal branch currents.</div>
              )}
            </div>
          )}

          {/* Separation Distance Detailed Tab */}
          {activeTab === 'separation' && (
            <div style={{ padding: '30px', height: '100%', overflowY: 'auto' }}>
              <h2 style={{ fontSize: '18px', color: '#38bdf8', marginTop: 0 }}>IEC 62305-3 §6.3 Separation Distance Engine</h2>
              {calcResult && verdict && (
                <div style={{ background: '#1e293b', padding: '20px', borderRadius: '8px', marginTop: '16px' }}>
                  <div style={{ fontSize: '14px', marginBottom: '8px' }}>
                    <b>Separation Check:</b> <span style={{ color: verdict.color, fontWeight: 800 }}>{verdict.label}</span> ({verdict.detail}){resultsStale ? ' — STALE (inputs changed)' : ''}
                  </div>
                  <div>Required Distance (s): <b>{calcResult.required_distance_s_m.toFixed(4)} m</b></div>
                  <div>Actual Physical Clearance: <b>{calcResult.actual_distance_m.toFixed(4)} m</b></div>
                  <div>Safety Margin: <b>{calcResult.safety_margin_m > 0 ? '+' : ''}{calcResult.safety_margin_m.toFixed(4)} m</b></div>
                  <pre style={{ background: '#0f172a', padding: '12px', borderRadius: '6px', fontSize: '12px', color: '#38bdf8', marginTop: '14px' }}>
                    {calcResult.formula_trace}
                  </pre>
                </div>
              )}
            </div>
          )}

          {/* Earthing Analysis Tab */}
          {activeTab === 'earthing' && (
            <div style={{ padding: '30px', height: '100%', overflowY: 'auto' }}>
              <h2 style={{ fontSize: '18px', color: '#38bdf8', marginTop: 0 }}>Earthing System & Potential Assessment</h2>
              {earthingResult && (
                <div style={{ background: '#1e293b', padding: '20px', borderRadius: '8px', marginTop: '16px' }}>
                  <div style={{ fontSize: '14px', marginBottom: '8px' }}>
                    <b>Status:</b> <span style={{ color: earthingResult.meets_recommended_10_ohm ? '#10b981' : '#f59e0b', fontWeight: 800 }}>{earthingResult.status}</span>
                  </div>
                  <div>Stationary Resistance (R_dc): <b>{earthingResult.stationary_resistance_r_ohm} ohm</b></div>
                  <div>Impulse Impedance (Z_imp): <b>{earthingResult.impulse_impedance_z_ohm} ohm</b></div>
                  <div>Effective Electrode Length: <b>{earthingResult.actual_effective_length_m} m</b> (Min IEC l1: {earthingResult.minimum_length_l1_m} m)</div>
                  <pre style={{ background: '#0f172a', padding: '12px', borderRadius: '6px', fontSize: '12px', color: '#38bdf8', marginTop: '14px' }}>
                    {earthingResult.method_details}
                  </pre>
                </div>
              )}
            </div>
          )}

          {/* D-016: generic runner exposing API endpoints not otherwise surfaced in the GUI */}
          {activeTab === 'calculations' && (
            <div style={{ padding: '30px', height: '100%', overflowY: 'auto' }}>
              <h2 style={{ fontSize: '18px', color: '#38bdf8', marginTop: 0 }}>Direct API Calculations</h2>
              <p style={{ fontSize: '12px', color: '#94a3b8', maxWidth: '760px' }}>
                Every payload below is an illustrative default validated against the FastAPI test suite
                (tests/test_gui_calc_presets.py). Results are raw API responses — interpret them with the
                traceability documentation, not as verified engineering answers. The IFC import endpoint is
                a multipart upload and is not available through this runner.
              </p>

              <div style={{ display: 'flex', gap: '10px', alignItems: 'center', margin: '16px 0' }}>
                <select
                  value={calcPresetId}
                  onChange={(e) => {
                    const preset = calcPresets.presets.find((pr) => pr.id === e.target.value)
                    if (!preset) return
                    setCalcPresetId(preset.id)
                    setCalcPayloadText(JSON.stringify('payload' in preset ? preset.payload : {}, null, 2))
                    setCalcRunResult(null)
                    setCalcRunError(null)
                  }}
                  style={{ padding: '8px', background: '#1e293b', color: '#e2e8f0', border: '1px solid #334155', borderRadius: '6px', fontSize: '12px' }}
                >
                  {calcPresets.presets.map((pr) => (
                    <option key={pr.id} value={pr.id}>{pr.label}</option>
                  ))}
                </select>
                <button
                  onClick={async () => {
                    const preset = calcPresets.presets.find((pr) => pr.id === calcPresetId)
                    if (!preset) return
                    setCalcRunning(true)
                    setCalcRunError(null)
                    setCalcRunResult(null)
                    try {
                      let body: string | undefined
                      if ('query' in preset) {
                        body = undefined
                      } else {
                        JSON.parse(calcPayloadText) // fail fast on bad JSON
                        body = calcPayloadText
                      }
                      const qs = 'query' in preset
                        ? '?' + Object.entries(preset.query as Record<string, string>)
                            .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`)
                            .join('&')
                        : ''
                      const res = await fetch(preset.endpoint + qs, {
                        method: 'POST',
                        headers: body ? { 'Content-Type': 'application/json' } : undefined,
                        body,
                      })
                      const text = await res.text()
                      if (!res.ok) {
                        setCalcRunError(`HTTP ${res.status}: ${text.slice(0, 600)}`)
                      } else {
                        try {
                          setCalcRunResult(JSON.stringify(JSON.parse(text), null, 2))
                        } catch {
                          setCalcRunResult(text)
                        }
                      }
                    } catch (err: any) {
                      setCalcRunError(`Request failed: ${err?.message || 'network error'}`)
                    } finally {
                      setCalcRunning(false)
                    }
                  }}
                  disabled={calcRunning}
                  style={{ padding: '8px 16px', background: '#0284c7', color: '#fff', border: 'none', borderRadius: '6px', fontWeight: 700, fontSize: '12px', cursor: calcRunning ? 'wait' : 'pointer' }}
                >
                  {calcRunning ? 'Running…' : 'Run'}
                </button>
              </div>

              {'query' in (calcPresets.presets.find((pr) => pr.id === calcPresetId) as any) ? (
                <pre style={{ background: '#0f172a', padding: '12px', borderRadius: '6px', fontSize: '12px', color: '#94a3b8' }}>
                  {(() => {
                    const preset = calcPresets.presets.find((pr) => pr.id === calcPresetId) as any
                    return `${preset.method} ${preset.endpoint}?${Object.entries(preset.query as Record<string, string>).map(([k, v]) => `${k}=${v}`).join('&')}`
                  })()}
                </pre>
              ) : (
                <textarea
                  value={calcPayloadText}
                  onChange={(e) => setCalcPayloadText(e.target.value)}
                  spellCheck={false}
                  style={{ width: '100%', minHeight: '240px', background: '#0f172a', color: '#e2e8f0', border: '1px solid #334155', borderRadius: '6px', padding: '12px', fontSize: '12px', fontFamily: 'ui-monospace, monospace' }}
                />
              )}

              {calcRunError && (
                <pre style={{ background: 'rgba(239, 68, 68, 0.12)', border: '1px solid #ef4444', color: '#f87171', padding: '12px', borderRadius: '6px', fontSize: '12px', marginTop: '12px' }}>
                  {calcRunError}
                </pre>
              )}
              {calcRunResult && (
                <pre style={{ background: '#0f172a', color: '#38bdf8', padding: '12px', borderRadius: '6px', fontSize: '12px', marginTop: '12px', maxHeight: '50vh', overflow: 'auto' }}>
                  {calcRunResult}
                </pre>
              )}
            </div>
          )}
        </main>
      </div>
      {/* Guided Project Wizard Modal */}
      <ProjectWizard
        isOpen={isWizardOpen}
        onClose={() => setIsWizardOpen(false)}
        onComplete={(pData) => {
          // D-036: build the solver inputs from the wizard's values directly —
          // this closure still sees the previous render's state, so reading it
          // after the setters below would run the solvers on the old project.
          const inputs: SolverInputs = {
            lpsClass: pData.lpsClass,
            buildingLength: pData.length,
            buildingWidth: pData.width,
            buildingHeight: pData.height,
            physicalClearance: pData.clearance,
            soilResistivity: pData.soilResistivity,
          }
          setProjectName(pData.name)
          setLpsClass(inputs.lpsClass)
          setBuildingLength(inputs.buildingLength)
          setBuildingWidth(inputs.buildingWidth)
          setBuildingHeight(inputs.buildingHeight)
          setSoilResistivity(inputs.soilResistivity)
          setPhysicalClearance(inputs.physicalClearance)
          void runAllCalculations(inputs)
        }}
      />

      {/* Standards & Help Manual Modal */}
      <HelpManual
        isOpen={isHelpOpen}
        onClose={() => setIsHelpOpen(false)}
      />
    </div>
  )
}

