import { Html } from '@react-three/drei';
import { useFrame } from '@react-three/fiber';
import { useRef } from 'react';
import * as THREE from 'three';
import { PlayerState } from '../poker/types';
import { SEAT_TRANSFORMS } from './tableLayout';

/**
 * Instant 0-KB 3D Carved Leather VIP Armchair rendered on Frame 1 while `vip_armchair.glb` streams in.
 */
export function FallbackArmchair({
  position,
  rotationY,
}: {
  position: [number, number, number];
  rotationY: number;
}) {
  return (
    <group position={position} rotation={[0, rotationY, 0]}>
      {/* Seat cushion */}
      <mesh position={[0, 0.46, 0]} castShadow receiveShadow>
        <boxGeometry args={[0.56, 0.1, 0.54]} />
        <meshStandardMaterial color="#241814" roughness={0.55} metalness={0.05} />
      </mesh>
      {/* High-back tufted leather backrest */}
      <mesh position={[0, 0.92, -0.23]} rotation={[-0.08, 0, 0]} castShadow receiveShadow>
        <boxGeometry args={[0.56, 0.88, 0.11]} />
        <meshStandardMaterial color="#2A1B16" roughness={0.48} metalness={0.06} />
      </mesh>
      {/* Walnut frame crest */}
      <mesh position={[0, 1.37, -0.265]} castShadow>
        <cylinderGeometry args={[0.28, 0.28, 0.08, 20, 1, false, 0, Math.PI]} />
        <meshStandardMaterial color="#3C2214" roughness={0.35} metalness={0.12} />
      </mesh>
      {/* Padded armrests */}
      <mesh position={[-0.28, 0.65, -0.02]} castShadow>
        <boxGeometry args={[0.07, 0.07, 0.46]} />
        <meshStandardMaterial color="#2A1B16" roughness={0.48} />
      </mesh>
      <mesh position={[0.28, 0.65, -0.02]} castShadow>
        <boxGeometry args={[0.07, 0.07, 0.46]} />
        <meshStandardMaterial color="#2A1B16" roughness={0.48} />
      </mesh>
      {/* 4 Walnut & Brass legs */}
      {(
        [
          [-0.23, 0.22, 0.21],
          [0.23, 0.22, 0.21],
          [-0.23, 0.22, -0.22],
          [0.23, 0.22, -0.22],
        ] as const
      ).map(([lx, ly, lz], idx) => (
        <mesh key={idx} position={[lx, ly, lz]} castShadow>
          <cylinderGeometry args={[0.026, 0.018, 0.44, 10]} />
          <meshStandardMaterial color="#341D11" roughness={0.38} />
        </mesh>
      ))}
    </group>
  );
}

/**
 * Instant 0-KB 3D Standing Monte Carlo Croupier rendered on Frame 1 while `dealer.glb` streams in.
 */
export function FallbackStandingDealer() {
  const upperRef = useRef<THREE.Group>(null);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime();
    if (upperRef.current) {
      upperRef.current.position.y = Math.sin(t * 1.6) * 0.004;
      upperRef.current.rotation.y = Math.sin(t * 0.45) * 0.06;
    }
  });

  return (
    <group position={[0, 0, -1.72]}>
      {/* Tailored trousers / lower torso behind table */}
      <mesh position={[0, 0.56, 0]} castShadow>
        <capsuleGeometry args={[0.16, 0.62, 8, 16]} />
        <meshStandardMaterial color="#15161B" roughness={0.75} />
      </mesh>

      <group ref={upperRef}>
        {/* Croupier waistcoat / tuxedo vest */}
        <mesh position={[0, 1.13, 0]} scale={[1.18, 1, 0.78]} castShadow>
          <capsuleGeometry args={[0.175, 0.36, 10, 20]} />
          <meshStandardMaterial color="#252324" roughness={0.62} />
        </mesh>
        {/* Crisp white dress shirt V-front */}
        <mesh position={[0, 1.24, 0.125]} rotation={[0.12, 0, 0]}>
          <coneGeometry args={[0.085, 0.24, 4]} />
          <meshStandardMaterial color="#F4F1EA" roughness={0.45} />
        </mesh>
        {/* Silk bow tie */}
        <mesh position={[0, 1.35, 0.135]}>
          <boxGeometry args={[0.075, 0.026, 0.02]} />
          <meshStandardMaterial color="#141418" roughness={0.4} />
        </mesh>
        {/* Shoulders & Arms poised toward chip rack */}
        <mesh position={[-0.24, 1.14, 0.08]} rotation={[0.42, 0, 0.16]} castShadow>
          <capsuleGeometry args={[0.052, 0.36, 8, 12]} />
          <meshStandardMaterial color="#3A3738" roughness={0.65} />
        </mesh>
        <mesh position={[0.24, 1.14, 0.08]} rotation={[0.42, 0, -0.16]} castShadow>
          <capsuleGeometry args={[0.052, 0.36, 8, 12]} />
          <meshStandardMaterial color="#3A3738" roughness={0.65} />
        </mesh>
        {/* Hands */}
        <mesh position={[-0.28, 0.91, 0.23]} castShadow>
          <sphereGeometry args={[0.042, 12, 12]} />
          <meshPhysicalMaterial color="#DFB499" roughness={0.48} clearcoat={0.12} />
        </mesh>
        <mesh position={[0.28, 0.91, 0.23]} castShadow>
          <sphereGeometry args={[0.042, 12, 12]} />
          <meshPhysicalMaterial color="#DFB499" roughness={0.48} clearcoat={0.12} />
        </mesh>
        {/* Neck & Sculpted Head */}
        <mesh position={[0, 1.41, 0.01]} castShadow>
          <cylinderGeometry args={[0.055, 0.062, 0.11, 14]} />
          <meshPhysicalMaterial color="#DFB499" roughness={0.46} clearcoat={0.12} />
        </mesh>
        <mesh position={[0, 1.54, 0.02]} scale={[0.92, 1.12, 0.98]} castShadow>
          <sphereGeometry args={[0.105, 22, 22]} />
          <meshPhysicalMaterial color="#E2B89D" roughness={0.44} clearcoat={0.14} />
        </mesh>
        {/* Groomed dark hair cap */}
        <mesh position={[0, 1.575, -0.005]} scale={[0.95, 1.05, 1.02]}>
          <sphereGeometry args={[0.106, 18, 16, 0, Math.PI * 2, 0, Math.PI * 0.56]} />
          <meshStandardMaterial color="#231E1B" roughness={0.7} />
        </mesh>
      </group>

      <pointLight position={[0.15, 1.66, 0.58]} intensity={0.52} distance={1.85} color="#FFEAD2" />
    </group>
  );
}

/**
 * Instant 0-KB 3D Seated VIP Opponent matching each persona's exact skin, hair, outfit & glasses palette,
 * rendered on Frame 1 while their high-definition 54-bone `.glb` model streams in over the network!
 */
export function FallbackSeatedVip({
  player,
  isActing = false,
  isDealer = false,
}: {
  player: PlayerState;
  isActing?: boolean;
  isDealer?: boolean;
}) {
  const seat = SEAT_TRANSFORMS[player.totalSeatSlot];
  const bodyRef = useRef<THREE.Group>(null);
  const headRef = useRef<THREE.Group>(null);

  useFrame(({ clock }) => {
    const t = clock.getElapsedTime() + player.seatIndex * 1.4;
    if (bodyRef.current) {
      bodyRef.current.position.y = Math.sin(t * 1.5) * 0.0035;
    }
    if (headRef.current) {
      headRef.current.rotation.y = Math.sin(t * 0.55) * 0.08;
      headRef.current.rotation.x = 0.06 + Math.cos(t * 0.4) * 0.03;
    }
  });

  if (!seat) return null;

  const app = player.persona?.appearance;
  const isFemale = app?.gender === 'female';
  const skinColor = app?.skinColor ?? '#E2B89D';
  const hairColor = app?.hairColor ?? '#241F1C';
  const outfitPrimary = app?.outfitPrimary ?? '#1B202B';
  const shirtColor = app?.shirtColor ?? '#F3F1EC';
  const accentColor = app?.accentColor ?? '#D4AF37';
  const hasGlasses = app?.accessory === 'glasses_gold';

  const showTalk =
    Boolean(player.tableTalk) &&
    player.tableTalkAt !== undefined &&
    Date.now() - player.tableTalkAt < 7200;

  return (
    <group position={seat.characterPos} rotation={[0, seat.facingYaw, 0]}>
      <group ref={bodyRef}>
        {/* Seated hips / lap on armchair cushion */}
        <mesh position={[0, 0.55, 0.04]} rotation={[Math.PI * 0.46, 0, 0]} castShadow>
          <capsuleGeometry args={[0.145, 0.28, 8, 14]} />
          <meshStandardMaterial color={outfitPrimary} roughness={0.62} />
        </mesh>

        {/* Tailored Suit Jacket or Haute Couture Evening Gown Torso */}
        <mesh
          position={[0, 0.89, -0.02]}
          rotation={[0.06, 0, 0]}
          scale={isFemale ? [0.98, 1.0, 0.74] : [1.15, 1.02, 0.78]}
          castShadow
        >
          <capsuleGeometry args={[0.165, 0.34, 10, 20]} />
          <meshPhysicalMaterial
            color={outfitPrimary}
            roughness={isFemale ? 0.42 : 0.58}
            sheen={0.45}
            sheenColor="#FFF5E4"
          />
        </mesh>

        {/* Collar / Neckline / Tie Accent */}
        <mesh position={[0, 1.03, 0.105]} rotation={[0.1, 0, 0]}>
          <coneGeometry args={[0.078, 0.2, 4]} />
          <meshStandardMaterial color={isFemale ? skinColor : shirtColor} roughness={0.46} />
        </mesh>
        {!isFemale && (
          <mesh position={[0, 1.02, 0.122]}>
            <boxGeometry args={[0.032, 0.15, 0.015]} />
            <meshStandardMaterial color={accentColor} roughness={0.38} metalness={0.2} />
          </mesh>
        )}

        {/* Left & Right Upper Arms + Forearms resting naturally toward table rail */}
        <mesh
          position={[isFemale ? -0.205 : -0.23, 0.92, 0.05]}
          rotation={[0.48, 0, 0.18]}
          castShadow
        >
          <capsuleGeometry args={[isFemale ? 0.042 : 0.052, 0.27, 8, 12]} />
          <meshStandardMaterial color={isFemale ? skinColor : outfitPrimary} roughness={0.55} />
        </mesh>
        <mesh
          position={[isFemale ? 0.205 : 0.23, 0.92, 0.05]}
          rotation={[0.48, 0, -0.18]}
          castShadow
        >
          <capsuleGeometry args={[isFemale ? 0.042 : 0.052, 0.27, 8, 12]} />
          <meshStandardMaterial color={isFemale ? skinColor : outfitPrimary} roughness={0.55} />
        </mesh>

        {/* Forearms & Hands poised near edge of padded rail */}
        <mesh position={[-0.22, 0.80, 0.24]} rotation={[1.25, 0, -0.22]} castShadow>
          <capsuleGeometry args={[0.038, 0.22, 8, 12]} />
          <meshStandardMaterial color={isFemale ? skinColor : outfitPrimary} roughness={0.52} />
        </mesh>
        <mesh position={[0.22, 0.80, 0.24]} rotation={[1.25, 0, 0.22]} castShadow>
          <capsuleGeometry args={[0.038, 0.22, 8, 12]} />
          <meshStandardMaterial color={isFemale ? skinColor : outfitPrimary} roughness={0.52} />
        </mesh>
        <mesh position={[-0.17, 0.785, 0.36]} castShadow>
          <sphereGeometry args={[0.038, 12, 12]} />
          <meshPhysicalMaterial color={skinColor} roughness={0.46} clearcoat={0.12} />
        </mesh>
        <mesh position={[0.17, 0.785, 0.36]} castShadow>
          <sphereGeometry args={[0.038, 12, 12]} />
          <meshPhysicalMaterial color={skinColor} roughness={0.46} clearcoat={0.12} />
        </mesh>

        {/* Neck & Sculpted Animated Head */}
        <mesh position={[0, 1.15, -0.01]} castShadow>
          <cylinderGeometry args={[0.048, 0.056, 0.11, 14]} />
          <meshPhysicalMaterial color={skinColor} roughness={0.45} clearcoat={0.12} />
        </mesh>

        <group ref={headRef} position={[0, 1.27, 0.01]}>
          <mesh scale={isFemale ? [0.88, 1.08, 0.94] : [0.93, 1.12, 0.98]} castShadow>
            <sphereGeometry args={[0.102, 22, 22]} />
            <meshPhysicalMaterial color={skinColor} roughness={0.42} clearcoat={0.15} />
          </mesh>
          {/* Styled Hair */}
          <mesh position={[0, 0.03, -0.01]} scale={[0.96, 1.05, 1.03]} castShadow>
            <sphereGeometry
              args={[0.104, 18, 16, 0, Math.PI * 2, 0, isFemale ? Math.PI * 0.66 : Math.PI * 0.56]}
            />
            <meshStandardMaterial color={hairColor} roughness={0.65} />
          </mesh>
          {isFemale && (
            <mesh position={[0, 0.03, -0.105]} castShadow>
              <sphereGeometry args={[0.052, 14, 14]} />
              <meshStandardMaterial color={hairColor} roughness={0.62} />
            </mesh>
          )}
          {/* Eyes */}
          <mesh position={[-0.034, 0.012, 0.088]}>
            <sphereGeometry args={[0.012, 10, 10]} />
            <meshPhysicalMaterial color="#1B1E24" roughness={0.05} clearcoat={1} />
          </mesh>
          <mesh position={[0.034, 0.012, 0.088]}>
            <sphereGeometry args={[0.012, 10, 10]} />
            <meshPhysicalMaterial color="#1B1E24" roughness={0.05} clearcoat={1} />
          </mesh>
          {/* 24K Gold Spectacles */}
          {hasGlasses && (
            <group position={[0, 0.014, 0.096]}>
              <mesh position={[-0.035, 0, 0]}>
                <torusGeometry args={[0.02, 0.0025, 8, 18]} />
                <meshStandardMaterial color="#E5C158" metalness={0.92} roughness={0.18} />
              </mesh>
              <mesh position={[0.035, 0, 0]}>
                <torusGeometry args={[0.02, 0.0025, 8, 18]} />
                <meshStandardMaterial color="#E5C158" metalness={0.92} roughness={0.18} />
              </mesh>
            </group>
          )}
        </group>
      </group>

      {/* Portrait Key Light */}
      <pointLight
        position={[0.18, 1.38, 0.54]}
        intensity={isActing ? 1.35 : 0.46}
        distance={isActing ? 2.35 : 1.6}
        color={isActing ? '#F8D889' : '#FFEAD2'}
      />

      {/* Full Live Nameplate & Table Talk Bubble */}
      <Html
        position={[0, player.totalSeatSlot % 2 === 0 ? 1.62 : 1.54, 0.04]}
        center
        distanceFactor={2.15}
        zIndexRange={[18, 0]}
        style={{ pointerEvents: 'none' }}
      >
        <div className="flex flex-col items-center gap-1 select-none whitespace-nowrap">
          {showTalk && (
            <div
              style={{ background: 'rgba(11, 13, 19, 0.96)' }}
              className="max-w-[215px] whitespace-normal text-center px-3 py-1.5 rounded-xl border border-gold-400/80 text-gold-100 text-[11px] font-serif shadow-gold-strong"
            >
              “{player.tableTalk}”
            </div>
          )}
          <div
            style={{
              background: isActing ? 'rgba(18, 20, 29, 0.96)' : 'rgba(10, 12, 17, 0.92)',
            }}
            className={`px-2.5 py-1 rounded-xl border ${
              isActing
                ? 'border-gold-400 shadow-gold-strong scale-105'
                : player.status === 'folded'
                  ? 'border-white/10 opacity-50'
                  : 'border-gold-500/40 shadow-lg'
            }`}
          >
            <div className="flex items-center gap-1.5">
              {isDealer && (
                <span className="w-3.5 h-3.5 rounded-full bg-gradient-to-br from-gold-200 to-gold-600 text-obsidian-950 font-bold text-[9px] flex items-center justify-center shadow">
                  D
                </span>
              )}
              <span className="text-[11px] font-semibold text-gold-100 tracking-wide">
                {player.name}
              </span>
              <span className="text-[9px] px-1.5 py-0.2 rounded bg-gold-500/20 text-gold-300 border border-gold-500/30">
                {player.persona?.tag ?? 'VIP'}
              </span>
            </div>
            <div className="mt-0.5 flex items-center justify-between gap-2.5 text-[10px]">
              <span className="font-mono font-semibold text-gold-300">
                ${player.chips.toLocaleString()}
              </span>
              {player.isThinking ? (
                <span className="text-amber-300 animate-pulse font-medium">DeepSeek 思考中...</span>
              ) : player.lastActionLabel ? (
                <span className="text-emerald-300 font-medium">{player.lastActionLabel}</span>
              ) : (
                <span className="text-zinc-400">待命</span>
              )}
            </div>
          </div>
        </div>
      </Html>
    </group>
  );
}
