import { Component, useMemo, useRef, type ReactNode } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { MathUtils, type Group, type MeshStandardMaterial } from 'three'
import { cssColor } from './cssColor'

export type Heat = 'cold' | 'warm' | 'hot'

function Face({ heat, reduced }: { heat: Heat; reduced: boolean }) {
  const face = useRef<Group>(null)
  const material = useRef<MeshStandardMaterial>(null)
  const colors = useMemo(() => ({
    body: cssColor('--color-orb'),
    pending: cssColor('--color-orb-pending'),
    light: cssColor('--color-orb-light'),
    shadow: cssColor('--color-orb-shadow'),
    features: cssColor('--color-orb-face'),
  }), [])

  useFrame((state, delta) => {
    if (material.current) {
      material.current.color.lerp(heat === 'hot' ? colors.pending : colors.body, reduced ? 1 : Math.min(delta * 4, 1))
    }
    if (!face.current || reduced) return
    face.current.rotation.y = MathUtils.damp(face.current.rotation.y, state.pointer.x * 0.16, 3, delta)
    face.current.rotation.x = MathUtils.damp(face.current.rotation.x, -state.pointer.y * 0.1, 3, delta)
  })

  return (
    <>
      <ambientLight intensity={1.2} />
      <directionalLight position={[3, 5, 6]} intensity={3} color={colors.light} />
      <directionalLight position={[-4, -2, 2]} intensity={1} color={colors.shadow} />
      <group ref={face}>
        <mesh>
          <sphereGeometry args={[1.15, 48, 32]} />
          <meshStandardMaterial ref={material} color={colors.body} roughness={0.3} metalness={0.05} />
        </mesh>
        {[-0.36, 0.36].map((x) => (
          <mesh key={x} position={[x, 0.2, 1.08]}>
            <sphereGeometry args={[0.085, 24, 16]} />
            <meshStandardMaterial color={colors.features} roughness={0.45} />
          </mesh>
        ))}
        <mesh position={[0, -0.15, 1.1]} rotation={[0, 0, Math.PI]}>
          <torusGeometry args={[0.28, 0.04, 12, 32, Math.PI]} />
          <meshStandardMaterial color={colors.features} roughness={0.45} />
        </mesh>
      </group>
    </>
  )
}

class Boundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    return this.state.failed ? null : this.props.children
  }
}

export default function Orb({ heat }: { heat: Heat }) {
  const reduced = useMemo(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches, [])
  return (
    <div className="orb" aria-hidden="true">
      <Boundary>
        <Canvas camera={{ position: [0, 0, 5.3], fov: 38 }} dpr={[1, 2]} gl={{ alpha: true, antialias: true }}>
          <Face heat={heat} reduced={reduced} />
        </Canvas>
      </Boundary>
    </div>
  )
}
