import React, { useRef, useState } from 'react';
import { useFrame } from '@react-three/fiber';
import { RoundedBox, MeshDistortMaterial, Text } from '@react-three/drei';
import * as THREE from 'three';
import THEME from '../Theme.tsx';

interface PanelProps {
  activeSkill: string;
  statusEvent: string;
  isProcessing: boolean;
  motion?: { x: number; y: number } | null;
}

export const Panel: React.FC<PanelProps> = ({ activeSkill, statusEvent, isProcessing, motion }) => {
  const panelRef = useRef<THREE.Mesh>(null);
  const ringRef = useRef<THREE.Mesh>(null);
  const coreRef = useRef<THREE.Mesh>(null);
  
  const gyroRing1Ref = useRef<THREE.Mesh>(null);
  const gyroRing2Ref = useRef<THREE.Mesh>(null);
  const particlesRef = useRef<THREE.Points>(null);
  
  const [hovered, setHovered] = useState(false);

  // Generate floating neural particles positions
  const particleCount = 120;
  const particlePositions = React.useMemo(() => {
    const pos = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount; i++) {
      pos[i * 3] = (Math.random() - 0.5) * 4.5;
      pos[i * 3 + 1] = (Math.random() - 0.5) * 3.0;
      pos[i * 3 + 2] = (Math.random() - 0.5) * 2.0;
    }
    return pos;
  }, []);

  // Levitating buoyancy & rotation animation
  useFrame((state) => {
    const elapsed = state.clock.getElapsedTime();
    
    if (panelRef.current) {
      // Float up and down + add webcam motion vector offset
      const motionY = motion ? motion.y * -0.7 : 0;
      const motionX = motion ? motion.x * 0.7 : 0;
      
      panelRef.current.position.y = Math.sin(elapsed * 1.2) * 0.15 + motionY;
      panelRef.current.position.x = motionX;
      
      // Slight pitch and roll rotations + add gesture steering angle
      panelRef.current.rotation.x = Math.sin(elapsed * 0.6) * 0.04 + (motion ? motion.y * 0.6 : 0);
      panelRef.current.rotation.y = Math.cos(elapsed * 0.8) * 0.04 + (motion ? motion.x * 0.6 : 0);
      
      // Smooth scale hover transitions + dynamic gesture scale
      const targetScale = hovered ? 1.08 : 1.0;
      panelRef.current.scale.lerp(new THREE.Vector3(targetScale, targetScale, targetScale), 0.1);
    }
    
    if (ringRef.current) {
      // Rotate the glowing outer border ring
      ringRef.current.rotation.z = elapsed * 0.4;
      // Oscillate thickness based on processing state
      const targetScaleZ = isProcessing ? 1.0 + Math.sin(elapsed * 8) * 0.1 : 1.0;
      ringRef.current.scale.lerp(new THREE.Vector3(1, 1, targetScaleZ), 0.15);
    }

    if (coreRef.current) {
      // Spin the core indicator
      coreRef.current.rotation.y = elapsed * 1.5;
      coreRef.current.rotation.x = elapsed * 0.8;
    }

    if (gyroRing1Ref.current) {
      // Rotates along X-axis
      gyroRing1Ref.current.rotation.x = elapsed * 0.7;
      gyroRing1Ref.current.rotation.y = elapsed * 0.2;
    }

    if (gyroRing2Ref.current) {
      // Rotates along Y-axis in opposite direction
      gyroRing2Ref.current.rotation.y = -elapsed * 0.5;
      gyroRing2Ref.current.rotation.z = elapsed * 0.3;
    }

    if (particlesRef.current) {
      // Rotate the entire particle cloud
      particlesRef.current.rotation.y = elapsed * 0.08;
      particlesRef.current.rotation.x = elapsed * 0.03;
    }
  });

  // Determine core colors depending on active skill
  const getSkillColor = () => {
    if (!isProcessing) return THEME.colors.cyan;
    switch (activeSkill) {
      case 'email': return '#a855f7'; // Purple
      case 'amazon': return '#f97316'; // Orange
      case 'music': return '#22c55e'; // Green
      case 'alarm': return '#e11d48'; // Red
      case 'weather': return '#eab308'; // Yellow
      case 'system': return '#6366f1'; // Indigo
      case 'reminder': return '#06b6d4'; // Cyan
      case 'search': return '#0ea5e9'; // Light Blue
      case 'ml_query': return '#d946ef'; // Magenta
      default: return THEME.colors.cyan;
    }
  };

  const getStatusText = () => {
    if (isProcessing) {
      return statusEvent ? statusEvent.toUpperCase().replace('_', ' ') : 'PROCESSING...';
    }
    return 'SYSTEM ONLINE';
  };

  return (
    <group position={[0, 0, 0]}>
      {/* Lights inside the 3D scene */}
      <ambientLight intensity={0.4} />
      <directionalLight position={[5, 5, 5]} intensity={1.0} />
      <pointLight position={[-5, 5, -5]} intensity={0.5} />
      <pointLight position={[0, -2, 2]} color={getSkillColor()} intensity={2.0} />

      {/* Floating Neural Particles */}
      <points ref={particlesRef}>
        <bufferGeometry>
          <bufferAttribute
            attach="attributes-position"
            args={[particlePositions, 3]}
          />
        </bufferGeometry>
        <pointsMaterial
          color={getSkillColor()}
          size={0.035}
          sizeAttenuation={true}
          transparent={true}
          opacity={0.6}
        />
      </points>

      {/* Main Glass Panel Group */}
      <mesh
        ref={panelRef}
        onPointerOver={() => setHovered(true)}
        onPointerOut={() => setHovered(false)}
      >
        {/* Base Frosted Glass Frame */}
        <RoundedBox
          args={[3.2, 2.0, 0.15]} // width, height, depth
          radius={0.12} // border radius
          smoothness={6}
        >
          <meshPhysicalMaterial
            roughness={THEME.glassMaterial.roughness}
            transmission={THEME.glassMaterial.transmission}
            thickness={THEME.glassMaterial.thickness}
            clearcoat={THEME.glassMaterial.clearcoat}
            clearcoatRoughness={THEME.glassMaterial.clearcoatRoughness}
            ior={THEME.glassMaterial.ior}
            color={THEME.glassMaterial.color}
            attenuationColor={THEME.glassMaterial.attenuationColor}
            attenuationDistance={THEME.glassMaterial.attenuationDistance}
          />
        </RoundedBox>

        {/* Dynamic Holographic Core (Morphing Waveform Sphere) */}
        <mesh ref={coreRef} position={[0, 0.25, 0.15]}>
          <sphereGeometry args={[0.35, 64, 64]} />
          <MeshDistortMaterial
            color={getSkillColor()}
            roughness={0.1}
            metalness={0.9}
            distort={isProcessing ? 0.6 : 0.25} // wobbles harder when working
            speed={isProcessing ? 4.0 : 1.5}
          />
        </mesh>

        {/* Outer Neon Glowing Orbit Ring */}
        <mesh ref={ringRef} position={[0, 0.25, 0.08]}>
          <torusGeometry args={[0.65, 0.03, 16, 100]} />
          <meshStandardMaterial
            color={getSkillColor()}
            emissive={getSkillColor()}
            emissiveIntensity={1.8}
            metalness={0.8}
          />
        </mesh>

        {/* Outer Gyro Ring 1 */}
        <mesh ref={gyroRing1Ref} position={[0, 0.25, 0.08]}>
          <torusGeometry args={[0.5, 0.008, 8, 48]} />
          <meshBasicMaterial
            color={getSkillColor()}
            wireframe={true}
            transparent={true}
            opacity={0.3}
          />
        </mesh>

        {/* Outer Gyro Ring 2 */}
        <mesh ref={gyroRing2Ref} position={[0, 0.25, 0.08]}>
          <torusGeometry args={[0.56, 0.01, 8, 48]} />
          <meshBasicMaterial
            color={getSkillColor()}
            wireframe={true}
            transparent={true}
            opacity={0.2}
          />
        </mesh>

        {/* HUD Text labels in 3D */}
        <Text
          position={[0, -0.4, 0.12]}
          fontSize={0.11}
          color="#94a3b8"
          font="https://fonts.gstatic.com/s/inter/v12/UcCO3FwrK3iLTeHuS_fvQtMwCp50KnMw2bo.woff" // Standard font URL
          anchorX="center"
          anchorY="middle"
        >
          PROXY APEX CORES
        </Text>

        <Text
          position={[0, -0.6, 0.12]}
          fontSize={0.16}
          color={getSkillColor()}
          font="https://fonts.gstatic.com/s/outfit/v11/F3w4wVvjS2qaqK6uG5v5.woff"
          anchorX="center"
          anchorY="middle"
          fontWeight="bold"
        >
          {getStatusText()}
        </Text>
      </mesh>
    </group>
  );
};

export default Panel;
