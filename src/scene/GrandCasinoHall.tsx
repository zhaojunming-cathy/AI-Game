import { Environment, MeshReflectorMaterial } from '@react-three/drei';
import { assetUrl } from '../assets/assetUrl';
import { useFrame } from '@react-three/fiber';
import { Suspense, useMemo, useRef } from 'react';
import * as THREE from 'three';
import { SceneAssetBoundary } from './SceneAssetBoundary';
import {
  getBlackGoldMarbleTextures,
  getCitySkylineTexture,
  getCreamMarbleTexture,
  getLeatherBumpTexture,
  getPersianRugTextures,
  getWalnutWoodTextures,
} from '../assets/textures';

/**
 * Empire Multi-Tier Crystal Chandelier suspended from the 16.5m Coffered Dome
 */
function CrystalChandelier({
  position,
  scale = 1,
  withPointLight = true,
}: {
  position: [number, number, number];
  scale?: number;
  withPointLight?: boolean;
}) {
  const tiers = [
    { y: 1.4, radius: 1.9, prisms: 28, h: 0.55 },
    { y: 0.85, radius: 1.42, prisms: 22, h: 0.52 },
    { y: 0.32, radius: 0.96, prisms: 16, h: 0.48 },
    { y: -0.15, radius: 0.48, prisms: 10, h: 0.42 },
  ];

  return (
    <group position={position} scale={scale}>
      {/* Heavy Gilded Suspension Chain & Ceiling Rose */}
      <mesh position={[0, 3.1, 0]}>
        <cylinderGeometry args={[0.04, 0.04, 3.4, 10]} />
        <meshStandardMaterial color="#DFB352" metalness={0.92} roughness={0.2} />
      </mesh>
      <mesh position={[0, 1.75, 0]}>
        <sphereGeometry args={[0.24, 16, 16]} />
        <meshStandardMaterial color="#E5BC5F" metalness={0.94} roughness={0.16} />
      </mesh>

      {/* Concentric Brass Hoops, Crystal Prisms & Warm Candle Bulbs */}
      {tiers.map((tier, tIdx) => (
        <group key={tIdx} position={[0, tier.y, 0]}>
          {/* Gilded Brass Ring */}
          <mesh rotation={[Math.PI / 2, 0, 0]}>
            <torusGeometry args={[tier.radius, 0.036, 12, 40]} />
            <meshStandardMaterial color="#E8BE61" metalness={0.94} roughness={0.18} />
          </mesh>

          {/* Hanging Cut-Crystal Prisms */}
          {Array.from({ length: tier.prisms }).map((_, i) => {
            const a = (i / tier.prisms) * Math.PI * 2;
            const px = Math.cos(a) * tier.radius;
            const pz = Math.sin(a) * tier.radius;
            return (
              <group key={i} position={[px, 0, pz]}>
                <mesh position={[0, -tier.h * 0.5, 0]}>
                  <cylinderGeometry args={[0.022, 0.008, tier.h, 6]} />
                  <meshPhysicalMaterial
                    color="#FFF8E8"
                    emissive="#FFD88A"
                    emissiveIntensity={0.42}
                    roughness={0.06}
                    metalness={0.1}
                    transmission={0.65}
                    transparent
                    opacity={0.9}
                  />
                </mesh>
                {/* Candle bulb every second position on outer 2 tiers */}
                {tIdx <= 1 && i % 2 === 0 && (
                  <group position={[Math.cos(a) * 0.12, 0.16, Math.sin(a) * 0.12]}>
                    <mesh position={[0, -0.06, 0]}>
                      <cylinderGeometry args={[0.014, 0.014, 0.12, 8]} />
                      <meshStandardMaterial color="#FAF3E3" roughness={0.3} />
                    </mesh>
                    <mesh position={[0, 0.03, 0]}>
                      <sphereGeometry args={[0.032, 10, 10]} />
                      <meshBasicMaterial color="#FFE29A" />
                    </mesh>
                  </group>
                )}
              </group>
            );
          })}
        </group>
      ))}

      {/* Bottom Crystal Finial */}
      <mesh position={[0, -0.58, 0]}>
        <octahedronGeometry args={[0.2, 1]} />
        <meshBasicMaterial color="#FFE6A8" />
      </mesh>

      {withPointLight && (
        <pointLight
          position={[0, 0.3, 0]}
          color="#FFD68A"
          intensity={38}
          distance={34}
          decay={1.45}
        />
      )}
    </group>
  );
}

/**
 * Towering 14m Fluted Corinthian Marble Column with Brass Capital, Plinth & Warm Sconce
 */
function CorinthianColumn({
  position,
  sconceSide = 1,
}: {
  position: [number, number, number];
  sconceSide?: 1 | -1;
}) {
  const creamMarble = useMemo(() => getCreamMarbleTexture(), []);

  return (
    <group position={position}>
      {/* Black Marble & Brushed Brass Tiered Pedestal Base */}
      <mesh position={[0, 0.45, 0]} castShadow receiveShadow>
        <boxGeometry args={[1.45, 0.9, 1.45]} />
        <meshStandardMaterial color="#111319" roughness={0.2} metalness={0.15} />
      </mesh>
      <mesh position={[0, 0.94, 0]}>
        <boxGeometry args={[1.52, 0.08, 1.52]} />
        <meshStandardMaterial color="#D6A94A" metalness={0.9} roughness={0.22} />
      </mesh>
      <mesh position={[0, 1.12, 0]}>
        <cylinderGeometry args={[0.58, 0.68, 0.28, 24]} />
        <meshStandardMaterial color="#DFB352" metalness={0.86} roughness={0.24} />
      </mesh>

      {/* 11.4m Fluted Natural Cream Calacatta Marble Shaft */}
      <mesh position={[0, 6.95, 0]} castShadow receiveShadow>
        <cylinderGeometry args={[0.48, 0.56, 11.4, 24]} />
        <meshStandardMaterial map={creamMarble} roughness={0.26} metalness={0.05} />
      </mesh>

      {/* Mid-height Brass Collar Ring */}
      <mesh position={[0, 4.2, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[0.55, 0.025, 10, 28]} />
        <meshStandardMaterial color="#DFB352" metalness={0.92} roughness={0.2} />
      </mesh>

      {/* Gilded Corinthian Capital & Entablature Abacus */}
      <mesh position={[0, 12.95, 0]}>
        <cylinderGeometry args={[0.78, 0.49, 0.68, 20]} />
        <meshStandardMaterial color="#D9AD4B" metalness={0.88} roughness={0.24} />
      </mesh>
      <mesh position={[0, 13.45, 0]}>
        <boxGeometry args={[1.65, 0.34, 1.65]} />
        <meshStandardMaterial map={creamMarble} roughness={0.3} />
      </mesh>

      {/* Architectural Brass Wall Sconce mounted at y = 2.9m facing inward */}
      <group position={[sconceSide * 0.57, 2.85, 0]}>
        <mesh>
          <boxGeometry args={[0.08, 0.36, 0.14]} />
          <meshStandardMaterial color="#E0B452" metalness={0.92} roughness={0.2} />
        </mesh>
        <mesh position={[sconceSide * 0.12, 0.14, 0]}>
          <cylinderGeometry args={[0.08, 0.04, 0.24, 14]} />
          <meshBasicMaterial color="#FFE19C" />
        </mesh>
      </group>
    </group>
  );
}

/**
 * Animated Roaring Marble Fireplace + Tufted Chesterfield Lounge Zone (West Salon)
 */
function FireplaceAndLounge({ position }: { position: [number, number, number] }) {
  const flame1Ref = useRef<THREE.Mesh>(null);
  const flame2Ref = useRef<THREE.Mesh>(null);
  const flame3Ref = useRef<THREE.Mesh>(null);
  const fireLightRef = useRef<THREE.PointLight>(null);
  const leatherBump = useMemo(() => getLeatherBumpTexture(), []);
  const walnut = useMemo(() => getWalnutWoodTextures(), []);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (flame1Ref.current) {
      flame1Ref.current.scale.y = 0.95 + Math.sin(t * 9.3) * 0.18;
      flame1Ref.current.position.x = Math.sin(t * 6.1) * 0.04;
    }
    if (flame2Ref.current) {
      flame2Ref.current.scale.y = 0.9 + Math.cos(t * 11.2) * 0.22;
    }
    if (flame3Ref.current) {
      flame3Ref.current.scale.y = 0.88 + Math.sin(t * 8.4 + 1.2) * 0.2;
    }
    if (fireLightRef.current) {
      fireLightRef.current.intensity = 16 + Math.sin(t * 10.5) * 2.8 + Math.cos(t * 16.2) * 1.4;
    }
  });

  return (
    <group position={position}>
      {/* Monumental Carved Obsidian-Marble Fireplace Hearth & Mantel (against West Wall, facing +X) */}
      <group position={[-2.4, 0, 0]} rotation={[0, Math.PI / 2, 0]}>
        {/* Chimney Breast rising 9m */}
        <mesh position={[0, 4.5, -0.35]} receiveShadow>
          <boxGeometry args={[5.2, 9.0, 0.9]} />
          <meshStandardMaterial map={walnut.map} roughness={0.36} />
        </mesh>

        {/* Gilded Overmantel Oil Painting / Mirror Frame */}
        <mesh position={[0, 4.3, 0.14]}>
          <boxGeometry args={[3.4, 3.6, 0.12]} />
          <meshStandardMaterial color="#D9AD4B" metalness={0.88} roughness={0.24} />
        </mesh>
        <mesh position={[0, 4.3, 0.21]}>
          <planeGeometry args={[3.0, 3.2]} />
          <meshStandardMaterial color="#18222F" metalness={0.82} roughness={0.14} />
        </mesh>

        {/* Carved Black-Gold Marble Mantel Surround */}
        <mesh position={[-1.65, 1.15, 0.25]} castShadow>
          <boxGeometry args={[0.7, 2.3, 0.7]} />
          <meshStandardMaterial color="#12141B" roughness={0.18} metalness={0.15} />
        </mesh>
        <mesh position={[1.65, 1.15, 0.25]} castShadow>
          <boxGeometry args={[0.7, 2.3, 0.7]} />
          <meshStandardMaterial color="#12141B" roughness={0.18} metalness={0.15} />
        </mesh>
        <mesh position={[0, 2.35, 0.3]}>
          <boxGeometry args={[4.4, 0.34, 0.85]} />
          <meshStandardMaterial color="#14161E" roughness={0.18} />
        </mesh>
        <mesh position={[0, 2.54, 0.34]}>
          <boxGeometry args={[4.55, 0.07, 0.92]} />
          <meshStandardMaterial color="#E2B757" metalness={0.92} roughness={0.2} />
        </mesh>

        {/* Dark Firebox Backplate (recessed behind logs & flames so roaring flames shine clearly!) */}
        <mesh position={[0, 1.0, -0.05]}>
          <boxGeometry args={[2.6, 2.0, 0.16]} />
          <meshStandardMaterial color="#0A0706" roughness={0.92} />
        </mesh>

        {/* Burning Charred Logs & Glowing Embers */}
        {[-0.4, 0.1, 0.45].map((lx, idx) => (
          <mesh
            key={idx}
            position={[lx, 0.22 + (idx % 2) * 0.08, 0.24]}
            rotation={[0, idx * 0.3, Math.PI / 2 + 0.1]}
          >
            <cylinderGeometry args={[0.09, 0.1, 1.2, 10]} />
            <meshStandardMaterial
              color="#23120B"
              emissive="#FF4500"
              emissiveIntensity={0.55}
              roughness={0.85}
            />
          </mesh>
        ))}

        {/* Volumetric-Style Layered Animated Flames */}
        <mesh ref={flame1Ref} position={[0, 0.68, 0.25]}>
          <coneGeometry args={[0.42, 0.95, 12]} />
          <meshBasicMaterial color="#FF7B1A" transparent opacity={0.88} />
        </mesh>
        <mesh ref={flame2Ref} position={[-0.38, 0.56, 0.27]}>
          <coneGeometry args={[0.28, 0.75, 10]} />
          <meshBasicMaterial color="#FFA834" transparent opacity={0.85} />
        </mesh>
        <mesh ref={flame3Ref} position={[0.38, 0.58, 0.26]}>
          <coneGeometry args={[0.3, 0.78, 10]} />
          <meshBasicMaterial color="#FFD166" transparent opacity={0.85} />
        </mesh>

        {/* Brass Fender Rail */}
        <mesh position={[0, 0.14, 0.62]}>
          <boxGeometry args={[3.2, 0.14, 0.06]} />
          <meshStandardMaterial color="#DFB352" metalness={0.9} roughness={0.22} />
        </mesh>

        <pointLight
          ref={fireLightRef}
          position={[0, 0.95, 1.1]}
          color="#FF9436"
          intensity={16}
          distance={16}
          decay={1.5}
        />
      </group>

      {/* Two Facing Tufted Chesterfield Leather Sofas & Marble Cocktail Table */}
      {[-2.2, 2.2].map((sz, idx) => (
        <group
          key={idx}
          position={[0.6, 0, sz]}
          rotation={[0, sz < 0 ? 0 : Math.PI, 0]}
        >
          {/* Sofa Seat & Backrest */}
          <mesh position={[0, 0.32, 0]} castShadow>
            <boxGeometry args={[2.3, 0.38, 0.92]} />
            <meshStandardMaterial
              color="#2A1517"
              bumpMap={leatherBump}
              bumpScale={0.005}
              roughness={0.42}
            />
          </mesh>
          <mesh position={[0, 0.68, -0.34]} castShadow>
            <boxGeometry args={[2.3, 0.52, 0.26]} />
            <meshStandardMaterial
              color="#251214"
              bumpMap={leatherBump}
              bumpScale={0.005}
              roughness={0.42}
            />
          </mesh>
          {[-1.08, 1.08].map((ax, i) => (
            <mesh key={i} position={[ax, 0.54, 0]} castShadow>
              <boxGeometry args={[0.24, 0.44, 0.92]} />
              <meshStandardMaterial color="#251214" bumpMap={leatherBump} roughness={0.42} />
            </mesh>
          ))}
        </group>
      ))}

      {/* Center Marble & Brass Low Cocktail Table */}
      <group position={[0.6, 0, 0]}>
        <mesh position={[0, 0.42, 0]} castShadow>
          <boxGeometry args={[1.5, 0.06, 0.9]} />
          <meshStandardMaterial color="#12131A" roughness={0.14} metalness={0.2} />
        </mesh>
        <mesh position={[0, 0.21, 0]}>
          <boxGeometry args={[1.38, 0.38, 0.78]} />
          <meshStandardMaterial color="#C89B3C" metalness={0.88} roughness={0.24} />
        </mesh>
        {/* Crystal Whiskey Decanter on Tray */}
        <mesh position={[0, 0.56, 0]}>
          <cylinderGeometry args={[0.04, 0.075, 0.22, 12]} />
          <meshStandardMaterial
            color="#D9822B"
            emissive="#8F4A0A"
            emissiveIntensity={0.35}
            roughness={0.1}
            metalness={0.2}
          />
        </mesh>
      </group>
    </group>
  );
}

/**
 * Luxury Walnut & Backlit Amber Crystal Liquor Bar (East Salon)
 */
function LuxuryCocktailBar({ position }: { position: [number, number, number] }) {
  const walnut = useMemo(() => getWalnutWoodTextures(), []);
  const bottleColors = ['#C87A28', '#8F242E', '#2A6B4C', '#D9A441', '#5C2D16'];

  return (
    <group position={position}>
      {/* Backlit Liquor Shelving Cabinet against East Wall */}
      <group position={[2.2, 0, 0]}>
        <mesh position={[0, 2.4, 0]}>
          <boxGeometry args={[0.7, 4.8, 6.8]} />
          <meshStandardMaterial map={walnut.map} roughness={0.34} />
        </mesh>
        {/* Warm Amber Backlit Alcove */}
        <mesh position={[-0.37, 2.55, 0]} rotation={[0, -Math.PI / 2, 0]}>
          <planeGeometry args={[6.0, 3.0]} />
          <meshBasicMaterial color="#FFB957" transparent opacity={0.32} />
        </mesh>

        {/* 3 Tiers of Glass Shelves & Crystal Spirit Bottles */}
        {[1.5, 2.4, 3.3].map((sy, tierIdx) => (
          <group key={tierIdx} position={[-0.52, sy, 0]}>
            <mesh>
              <boxGeometry args={[0.35, 0.04, 5.9]} />
              <meshStandardMaterial color="#DFB352" metalness={0.9} roughness={0.18} />
            </mesh>
            {Array.from({ length: 14 }).map((_, bIdx) => (
              <mesh
                key={bIdx}
                position={[-0.04, 0.19, -2.5 + bIdx * 0.38]}
              >
                <cylinderGeometry args={[0.042, 0.048, 0.32, 10]} />
                <meshStandardMaterial
                  color={bottleColors[(bIdx + tierIdx) % bottleColors.length]}
                  emissive={bottleColors[(bIdx + tierIdx) % bottleColors.length]}
                  emissiveIntensity={0.45}
                  roughness={0.12}
                  metalness={0.15}
                />
              </mesh>
            ))}
          </group>
        ))}

        <pointLight
          position={[-1.2, 2.8, 0]}
          color="#FFC46B"
          intensity={14}
          distance={14}
          decay={1.5}
        />
      </group>

      {/* Front Walnut & Polished Black-Marble Bar Counter + Brass Foot Rail */}
      <group position={[0.2, 0, 0]}>
        <mesh position={[0, 0.56, 0]} castShadow>
          <boxGeometry args={[0.9, 1.12, 6.4]} />
          <meshStandardMaterial map={walnut.map} roughness={0.32} />
        </mesh>
        <mesh position={[0, 1.15, 0]}>
          <boxGeometry args={[1.08, 0.07, 6.6]} />
          <meshStandardMaterial color="#101218" roughness={0.12} metalness={0.2} />
        </mesh>
        {/* Brushed Brass Foot Rail */}
        <mesh position={[-0.56, 0.18, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.025, 0.025, 6.3, 12]} />
          <meshStandardMaterial color="#E2B757" metalness={0.92} roughness={0.18} />
        </mesh>

        {/* 5 Velvet & Brass High Barstools */}
        {[-2.2, -1.1, 0, 1.1, 2.2].map((bz, idx) => (
          <group key={idx} position={[-1.05, 0, bz]}>
            <mesh position={[0, 0.39, 0]}>
              <cylinderGeometry args={[0.03, 0.04, 0.78, 12]} />
              <meshStandardMaterial color="#D9AD4B" metalness={0.9} roughness={0.2} />
            </mesh>
            <mesh position={[0, 0.8, 0]} castShadow>
              <cylinderGeometry args={[0.22, 0.21, 0.09, 20]} />
              <meshStandardMaterial color="#4A121B" roughness={0.48} />
            </mesh>
          </group>
        ))}
      </group>
    </group>
  );
}

/**
 * Twin Sweeping Curved Imperial Marble Staircases ascending to the North Mezzanine Balcony
 */
function CurvedGrandStaircase({ side }: { side: -1 | 1 }) {
  const creamMarble = useMemo(() => getCreamMarbleTexture(), []);
  const stepCount = 20;
  const totalHeight = 5.2;

  const steps = useMemo(() => {
    const arr = [];
    for (let i = 0; i < stepCount; i++) {
      const t = i / (stepCount - 1);
      // Sweep along a graceful 95-degree curve from salon floor up to North mezzanine at z = -19.5
      const angle = side === -1 ? Math.PI * (0.12 + t * 0.52) : Math.PI * (0.88 - t * 0.52);
      const radius = 5.2;
      const centerX = side * 11.2;
      const centerZ = -17.2;

      const x = centerX - side * Math.cos(t * Math.PI * 0.52) * radius;
      const z = centerZ + Math.cos(t * Math.PI * 0.52 + 0.4) * 3.8 - t * 3.2;
      const y = (i + 0.5) * (totalHeight / stepCount);
      const rotY = side * (-0.35 + t * 1.1);

      arr.push({ x, y, z, rotY, angle });
    }
    return arr;
  }, [side]);

  return (
    <group>
      {steps.map((st, idx) => (
        <group key={idx} position={[st.x, st.y, st.z]} rotation={[0, st.rotY, 0]}>
          {/* Solid Calacatta Marble Step Block down to stringer */}
          <mesh castShadow receiveShadow>
            <boxGeometry args={[2.1, 0.28, 0.52]} />
            <meshStandardMaterial map={creamMarble} roughness={0.25} metalness={0.05} />
          </mesh>
          {/* Crimson Carpet Runner down center of marble stairs */}
          <mesh position={[0, 0.145, 0]}>
            <boxGeometry args={[1.15, 0.015, 0.53]} />
            <meshStandardMaterial color="#5B121D" roughness={0.75} />
          </mesh>
          {/* Inner & Outer Wrought-Brass Balusters & Handrail */}
          {[-0.96, 0.96].map((bx, bIdx) => (
            <group key={bIdx} position={[bx, 0.58, 0]}>
              <mesh>
                <cylinderGeometry args={[0.018, 0.022, 0.92, 8]} />
                <meshStandardMaterial color="#DFB352" metalness={0.92} roughness={0.2} />
              </mesh>
              <mesh position={[0, 0.48, 0]} rotation={[0.24, 0, 0]}>
                <boxGeometry args={[0.07, 0.055, 0.62]} />
                <meshStandardMaterial color="#3B2114" roughness={0.28} />
              </mesh>
            </group>
          ))}
        </group>
      ))}
    </group>
  );
}

/**
 * Complete 36m × 46m × 16.5m Grand Monte Carlo VIP Salon Hall
 */
export function GrandCasinoHall() {
  const marble = useMemo(() => getBlackGoldMarbleTextures(), []);
  const rug = useMemo(() => getPersianRugTextures(), []);
  const walnut = useMemo(() => getWalnutWoodTextures(), []);
  const creamMarble = useMemo(() => getCreamMarbleTexture(), []);
  const skyline = useMemo(() => getCitySkylineTexture(), []);

  return (
    <group>
      {/* Local Ballroom HDRI isolated in its own Suspense/ErrorBoundary so hall geometry & lights render on Frame 1 */}
      <color attach="background" args={['#090A10']} />
      <SceneAssetBoundary>
        <Suspense fallback={null}>
          <Environment
            files={assetUrl('/hdri/ballroom_2k.hdr')}
            background={false}
            environmentIntensity={0.45}
          />
        </Suspense>
      </SceneAssetBoundary>

      {/* Subtle Atmospheric Depth Fog for 46m Architectural Perspective */}
      <fog attach="fog" args={['#090A10', 24, 58]} />

      {/* Base Ambient & Hemisphere Fill */}
      <ambientLight intensity={0.42} color="#FFEBD2" />
      <hemisphereLight args={['#FFE4B8', '#1A1614', 0.48]} />

      {/* Balanced Overhead Poker Table Spotlight (offset slightly toward +Z so flat community cards have zero specular glare!) */}
      <spotLight
        position={[0, 6.4, 0.85]}
        angle={0.64}
        penumbra={0.86}
        intensity={13.5}
        distance={18}
        decay={1.32}
        color="#FFEEC8"
        castShadow
        shadow-mapSize-width={2048}
        shadow-mapSize-height={2048}
        shadow-bias={-0.00025}
      />

      {/* 1. Polished Nero Portoro Black-Gold Marble Floor (38m × 48m) with Real-Time Planar Reflections */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.005, -1]} receiveShadow>
        <planeGeometry args={[38, 48]} />
        <MeshReflectorMaterial
          mirror={0.36}
          blur={[260, 90]}
          resolution={512}
          mixBlur={0.85}
          mixStrength={1.25}
          roughness={0.18}
          metalness={0.25}
          depthScale={0.5}
          minDepthThreshold={0.4}
          maxDepthThreshold={1.4}
          map={marble.map}
          roughnessMap={marble.roughnessMap}
        />
      </mesh>

      {/* 2. Plush Hand-Knotted Royal Persian Carpet under Core Poker Table Zone (8.8m × 6.4m) */}
      <group position={[0, 0.004, 0]}>
        <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
          <planeGeometry args={[8.8, 6.4]} />
          <meshStandardMaterial
            map={rug.map}
            bumpMap={rug.bumpMap}
            bumpScale={0.012}
            roughness={0.86}
            metalness={0.02}
          />
        </mesh>
        {/* Golden Silk Fringe Trims on East & West Carpet Ends */}
        {[-4.44, 4.44].map((fx, i) => (
          <mesh key={i} rotation={[-Math.PI / 2, 0, 0]} position={[fx, 0.001, 0]}>
            <planeGeometry args={[0.09, 6.4]} />
            <meshStandardMaterial color="#D8AE52" roughness={0.65} metalness={0.3} />
          </mesh>
        ))}
      </group>

      {/* 3. Grand Coffered Ceiling (y = 14.2m) & Carved Central Cupola Dome (y = 16.6m) */}
      <group position={[0, 14.2, -1]}>
        {/* Outer Coffered Ceiling Slabs leaving Central Dome Opening */}
        {[
          [0, -15.5, 38, 17],
          [0, 15.5, 38, 17],
          [-13.5, 0, 11, 14],
          [13.5, 0, 11, 14],
        ].map(([cx, cz, cw, cd], idx) => (
          <mesh key={idx} position={[cx, 0, cz]}>
            <boxGeometry args={[cw, 0.4, cd]} />
            <meshStandardMaterial color="#181512" roughness={0.55} />
          </mesh>
        ))}

        {/* Gilded Coffered Ceiling Beams Grid */}
        {[-16, -8, 8, 16].map((bz, i) => (
          <mesh key={`bz_${i}`} position={[0, -0.22, bz]}>
            <boxGeometry args={[36, 0.35, 0.55]} />
            <meshStandardMaterial color="#C5983E" metalness={0.82} roughness={0.28} />
          </mesh>
        ))}
        {[-14, -8.6, 8.6, 14].map((bx, i) => (
          <mesh key={`bx_${i}`} position={[bx, -0.22, 0]}>
            <boxGeometry args={[0.55, 0.35, 46]} />
            <meshStandardMaterial color="#C5983E" metalness={0.82} roughness={0.28} />
          </mesh>
        ))}

        {/* Carved Octagonal / Elliptical Coffered Cupola Dome soaring to 16.8m */}
        <group position={[0, 0.1, 0]}>
          {/* Illuminated Gilded Drum Ring */}
          <mesh rotation={[Math.PI / 2, 0, 0]}>
            <torusGeometry args={[7.8, 0.35, 16, 48]} />
            <meshStandardMaterial color="#DFB352" metalness={0.88} roughness={0.22} />
          </mesh>
          {/* Vaulted Dome Shell */}
          <mesh position={[0, 0.2, 0]} scale={[1.05, 0.36, 1.05]}>
            <sphereGeometry args={[7.8, 36, 20, 0, Math.PI * 2, 0, Math.PI / 2]} />
            <meshStandardMaterial
              color="#261F18"
              emissive="#4A3518"
              emissiveIntensity={0.35}
              roughness={0.48}
              side={THREE.BackSide}
            />
          </mesh>
          {/* 12 Carved Radial Gilded Ribs inside the Dome */}
          {Array.from({ length: 12 }).map((_, rIdx) => (
            <mesh
              key={rIdx}
              position={[0, 0.2, 0]}
              rotation={[0, (rIdx * Math.PI) / 12, 0]}
              scale={[1.04, 0.35, 1.04]}
            >
              <torusGeometry args={[7.65, 0.09, 8, 32, Math.PI]} />
              <meshStandardMaterial color="#E2B757" metalness={0.9} roughness={0.22} />
            </mesh>
          ))}
        </group>
      </group>

      {/* 4. Three Monumental Empire Crystal Chandeliers (hung at luxurious salon height y=6.8m..8.2m) */}
      <CrystalChandelier position={[0, 6.8, -0.5]} scale={1.22} withPointLight />
      <CrystalChandelier position={[0, 7.8, -11.5]} scale={0.92} withPointLight />
      <CrystalChandelier position={[0, 7.8, 10.5]} scale={0.85} withPointLight={false} />

      {/* 5. Twelve Towering Fluted Corinthian Natural Marble Columns */}
      {[-16.5, -10.5, -4.5, 1.5, 7.5, 13.5].map((cz, idx) => (
        <group key={idx}>
          <CorinthianColumn position={[-8.8, 0, cz]} sconceSide={1} />
          <CorinthianColumn position={[8.8, 0, cz]} sconceSide={-1} />
        </group>
      ))}

      {/* 6. Perimeter Walnut Wainscoting Walls & Brushed Brass Moldings */}
      {/* West Wall (x = -18m) & East Wall (x = +18m) */}
      {[-18, 18].map((wx, sideIdx) => (
        <group key={sideIdx} position={[wx, 0, -1]}>
          {/* Upper Classical Plaster Wall */}
          <mesh position={[0, 9.5, 0]} receiveShadow>
            <boxGeometry args={[0.5, 10.0, 48]} />
            <meshStandardMaterial color="#1B1918" roughness={0.62} />
          </mesh>
          {/* Lower 4.5m Dark Burr Walnut Wainscoting */}
          <mesh position={[wx < 0 ? 0.12 : -0.12, 2.25, 0]} receiveShadow>
            <boxGeometry args={[0.45, 4.5, 48]} />
            <meshStandardMaterial
              map={walnut.map}
              bumpMap={walnut.bumpMap}
              bumpScale={0.008}
              roughness={0.34}
            />
          </mesh>
          {/* Brushed Brass Dado & Baseboard Trim Lines */}
          {[0.25, 1.4, 4.5, 13.8].map((ty, tIdx) => (
            <mesh key={tIdx} position={[wx < 0 ? 0.36 : -0.36, ty, 0]}>
              <boxGeometry args={[0.06, 0.08, 47.6]} />
              <meshStandardMaterial color="#DFB352" metalness={0.9} roughness={0.22} />
            </mesh>
          ))}
        </group>
      ))}

      {/* South Rear Grand Entrance Wall behind Player (z = +22m) */}
      <group position={[0, 0, 22]}>
        <mesh position={[0, 7.1, 0]}>
          <boxGeometry args={[37, 14.2, 0.6]} />
          <meshStandardMaterial map={walnut.map} roughness={0.38} />
        </mesh>
        {/* Monumental Double Mahogany & Brass VIP Salon Doors */}
        <mesh position={[0, 3.2, -0.35]}>
          <boxGeometry args={[4.6, 6.4, 0.18]} />
          <meshStandardMaterial color="#26150D" roughness={0.28} />
        </mesh>
        <mesh position={[0, 3.2, -0.45]}>
          <boxGeometry args={[4.8, 6.6, 0.06]} />
          <meshStandardMaterial color="#D9AD4B" metalness={0.88} roughness={0.22} />
        </mesh>
      </group>

      {/* 7. Mid-Ground West Lounge: Roaring Marble Fireplace & Chesterfield Sofas (framed cleanly between columns!) */}
      <FireplaceAndLounge position={[-14.8, 0, -6.2]} />

      {/* 8. Mid-Ground East Lounge: Luxury Cocktail Bar & Backlit Spirits (framed cleanly between columns!) */}
      <LuxuryCocktailBar position={[14.8, 0, -6.2]} />

      {/* 9. Far-Ground North Vista (z = -23m): 5 Towering Arched Windows + Walnut Dado Sill + Night City Skyline */}
      <group position={[0, 0, -23]}>
        {/* Curved Panoramic Monte Carlo Night City Skyline outside the Arched Windows (raised so horizon aligns with window sill!) */}
        <mesh position={[0, 9.2, -5.5]}>
          <planeGeometry args={[46, 18]} />
          <meshBasicMaterial map={skyline} />
        </mesh>

        {/* Authentic 1.75m Burr-Walnut & Black-Marble Window Dado Sill Wall along North Facade */}
        <mesh position={[0, 0.88, 0]} receiveShadow>
          <boxGeometry args={[37, 1.76, 0.92]} />
          <meshStandardMaterial
            map={walnut.map}
            bumpMap={walnut.bumpMap}
            bumpScale={0.008}
            roughness={0.32}
          />
        </mesh>
        <mesh position={[0, 1.78, 0.02]}>
          <boxGeometry args={[37.2, 0.09, 1.02]} />
          <meshStandardMaterial color="#DFB352" metalness={0.9} roughness={0.22} />
        </mesh>

        {/* 6 Stone/Marble Pier Pillars forming 5 Monumental Arched Floor-to-Ceiling Windows */}
        {[-15, -9, -3, 3, 9, 15].map((px, idx) => (
          <group key={idx} position={[px, 0, 0]}>
            <mesh position={[0, 7.1, 0]}>
              <boxGeometry args={[1.45, 14.2, 0.85]} />
              <meshStandardMaterial map={creamMarble} roughness={0.32} />
            </mesh>
            {/* Crimson Velvet Drapery Panels flanking each Window */}
            {idx < 5 && (
              <>
                <mesh position={[0.92, 5.4, 0.35]}>
                  <cylinderGeometry args={[0.22, 0.28, 10.8, 12]} />
                  <meshStandardMaterial color="#4B0F19" roughness={0.72} />
                </mesh>
                <mesh position={[5.08, 5.4, 0.35]}>
                  <cylinderGeometry args={[0.22, 0.28, 10.8, 12]} />
                  <meshStandardMaterial color="#4B0F19" roughness={0.72} />
                </mesh>
              </>
            )}
          </group>
        ))}

        {/* Arched Spandrel Header & Brass Window Mullions across the 5 Arches */}
        <mesh position={[0, 12.6, 0]}>
          <boxGeometry args={[37, 3.2, 0.85]} />
          <meshStandardMaterial map={creamMarble} roughness={0.34} />
        </mesh>
        {[-12, -6, 0, 6, 12].map((wx, idx) => (
          <group key={idx} position={[wx, 5.5, 0]}>
            {/* Roman Arch Brass Trim */}
            <mesh position={[0, 4.1, 0.1]}>
              <torusGeometry args={[2.25, 0.08, 10, 28, Math.PI]} />
              <meshStandardMaterial color="#DFB352" metalness={0.9} roughness={0.22} />
            </mesh>
            {/* Subtle Glass Mullion Bars */}
            {[-0.75, 0.75].map((mx, mIdx) => (
              <mesh key={mIdx} position={[mx, -0.3, 0.05]}>
                <boxGeometry args={[0.045, 10.2, 0.06]} />
                <meshStandardMaterial color="#C89E44" metalness={0.88} roughness={0.24} />
              </mesh>
            ))}
            {[2.0, -1.2].map((my, mIdx) => (
              <mesh key={mIdx} position={[0, my, 0.05]}>
                <boxGeometry args={[4.5, 0.045, 0.06]} />
                <meshStandardMaterial color="#C89E44" metalness={0.88} roughness={0.24} />
              </mesh>
            ))}
          </group>
        ))}

        {/* Upper Mezzanine Marble Balcony Gallery at y = 5.2m connecting the Twin Staircases */}
        <group position={[0, 5.2, 2.2]}>
          <mesh receiveShadow>
            <boxGeometry args={[14.5, 0.35, 3.6]} />
            <meshStandardMaterial map={creamMarble} roughness={0.28} />
          </mesh>
          {/* Brass Balustrade along Mezzanine Edge */}
          <mesh position={[0, 0.98, 1.72]}>
            <boxGeometry args={[14.5, 0.08, 0.1]} />
            <meshStandardMaterial color="#E0B452" metalness={0.92} roughness={0.18} />
          </mesh>
          {Array.from({ length: 29 }).map((_, bIdx) => (
            <mesh key={bIdx} position={[-7 + bIdx * 0.5, 0.52, 1.72]}>
              <cylinderGeometry args={[0.022, 0.026, 0.9, 8]} />
              <meshStandardMaterial color="#DFB352" metalness={0.9} roughness={0.22} />
            </mesh>
          ))}
        </group>
      </group>

      {/* Twin Sweeping Curved Imperial Marble Staircases (Left & Right) */}
      <CurvedGrandStaircase side={-1} />
      <CurvedGrandStaircase side={1} />
    </group>
  );
}
