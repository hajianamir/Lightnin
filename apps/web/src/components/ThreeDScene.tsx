import { Canvas } from '@react-three/fiber'
import { Grid, Line, OrbitControls } from '@react-three/drei'

type Vector3 = [number, number, number]
type Rod = { id: string; x: number; y: number; z: number }
type DownConductor = { id: string; x: number; z: number }
type CalculationResult = { pass_compliance: boolean } | null

interface ThreeDSceneProps {
  cameraPosition: Vector3
  buildingLength: number
  buildingWidth: number
  buildingHeight: number
  showBuilding: boolean
  showMeshGrid: boolean
  showRods: boolean
  showDownConductors: boolean
  showSpherePenetration: boolean
  showCurrentHeatmap: boolean
  showEquipment: boolean
  rods: Rod[]
  downConductors: DownConductor[]
  rodHeight: number
  sphereRadius: number
  targetEquipment: { x: number; y: number; z: number; size: Vector3 }
  calcResult: CalculationResult
}

export default function ThreeDScene({
  cameraPosition,
  buildingLength,
  buildingWidth,
  buildingHeight,
  showBuilding,
  showMeshGrid,
  showRods,
  showDownConductors,
  showSpherePenetration,
  showCurrentHeatmap,
  showEquipment,
  rods,
  downConductors,
  rodHeight,
  sphereRadius,
  targetEquipment,
  calcResult,
}: ThreeDSceneProps) {
  return (
    <Canvas camera={{ position: cameraPosition, fov: 45 }}>
      <ambientLight intensity={0.8} />
      <directionalLight position={[30, 50, 30]} intensity={1.5} />
      <Grid args={[100, 100]} cellColor="#1e293b" sectionColor="#0284c7" />
      <OrbitControls />

      {showBuilding && (
        <mesh position={[0, buildingHeight / 2, 0]}>
          <boxGeometry args={[buildingLength, buildingHeight, buildingWidth]} />
          <meshStandardMaterial color="#1e293b" opacity={0.7} transparent />
        </mesh>
      )}

      {showMeshGrid && (
        <group position={[0, buildingHeight + 0.05, 0]}>
          <Line
            points={[
              [-buildingLength / 2, 0, -buildingWidth / 2],
              [buildingLength / 2, 0, -buildingWidth / 2],
              [buildingLength / 2, 0, buildingWidth / 2],
              [-buildingLength / 2, 0, buildingWidth / 2],
              [-buildingLength / 2, 0, -buildingWidth / 2],
            ]}
            color="#eab308"
            lineWidth={3}
          />
        </group>
      )}

      {showRods &&
        rods.map((rod) => (
          <group key={rod.id} position={[rod.x, rod.y, rod.z]}>
            <mesh position={[0, rodHeight / 2, 0]}>
              <cylinderGeometry args={[0.04, 0.06, rodHeight]} />
              <meshStandardMaterial color="#f59e0b" roughness={0.3} metalness={0.8} />
            </mesh>
            <mesh position={[0, rodHeight, 0]}>
              <sphereGeometry args={[0.15, 16, 16]} />
              <meshStandardMaterial color="#ef4444" />
            </mesh>
          </group>
        ))}

      {showDownConductors &&
        downConductors.map((conductor, index) => {
          const segmentColor = showCurrentHeatmap
            ? index % 2 === 0
              ? '#38bdf8'
              : '#10b981'
            : '#38bdf8'
          return (
            <group key={conductor.id} position={[conductor.x, 0, conductor.z]}>
              <mesh position={[0, buildingHeight / 2, 0]}>
                <cylinderGeometry args={[0.05, 0.05, buildingHeight]} />
                <meshStandardMaterial color={segmentColor} roughness={0.4} metalness={0.6} />
              </mesh>
              <mesh position={[0, -0.5, 0]}>
                <cylinderGeometry args={[0.12, 0.12, 1.0]} />
                <meshStandardMaterial color="#64748b" />
              </mesh>
            </group>
          )
        })}

      {showSpherePenetration && (
        <mesh
          position={[0, buildingHeight + rodHeight - sphereRadius * 0.1, 0]}
          rotation={[-Math.PI / 2, 0, 0]}
        >
          <ringGeometry args={[0, Math.min(buildingLength, buildingWidth) * 0.7, 32]} />
          <meshStandardMaterial color="#38bdf8" opacity={0.15} transparent wireframe />
        </mesh>
      )}

      {showEquipment && (
        <group position={[targetEquipment.x, targetEquipment.y, targetEquipment.z]}>
          <mesh>
            <boxGeometry args={targetEquipment.size} />
            <meshStandardMaterial color="#475569" roughness={0.5} />
          </mesh>
          {calcResult && (
            <Line
              points={[[0, 0, 0], [-4.0, 0, -3.0]]}
              color={calcResult.pass_compliance ? '#10b981' : '#ef4444'}
              lineWidth={3}
              dashed
            />
          )}
        </group>
      )}
    </Canvas>
  )
}
