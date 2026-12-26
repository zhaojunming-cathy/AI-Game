import { Html } from '@react-three/drei';
import { useFrame } from '@react-three/fiber';
import { useEffect, useMemo, useRef } from 'react';
import * as THREE from 'three';
import {
  ChipSpec,
  decomposeChips,
  getCardBackTexture,
  getCardFaceTexture,
  getChipTextures,
  getEmeraldFeltTextures,
  getLeatherBumpTexture,
  getWalnutWoodTextures,
} from '../assets/textures';
import { TableEngineState } from '../poker/engine';
import { Card } from '../poker/types';
import { useGameStore } from '../store/gameStore';
import {
  BURN_PILE_POS,
  DEALER_SHOE_POS,
  FELT_RX,
  FELT_RZ,
  MUCK_PILE_POS,
  RAIL_RX,
  RAIL_RZ,
  SEAT_TRANSFORMS,
  TABLE_HEIGHT,
} from './tableLayout';

const CARD_W = 0.092;
const CARD_H = 0.132;
const CARD_THICK = 0.0018;

/**
 * Single 3D Casino Ceramic Chip
 */
function SingleChipMesh({
  spec,
  position,
  rotationY = 0,
}: {
  spec: ChipSpec;
  position: [number, number, number];
  rotationY?: number;
}) {
  const { topMap, sideMap } = useMemo(() => getChipTextures(spec), [spec]);

  return (
    <mesh position={position} rotation={[0, rotationY, 0]} castShadow receiveShadow>
      <cylinderGeometry args={[0.022, 0.022, 0.0038, 24]} />
      <meshStandardMaterial attach="material-0" map={sideMap} roughness={0.32} metalness={0.08} />
      <meshStandardMaterial attach="material-1" map={topMap} roughness={0.28} metalness={0.12} />
      <meshStandardMaterial attach="material-2" map={topMap} roughness={0.28} metalness={0.12} />
    </mesh>
  );
}

/**
 * Multi-Denomination 3D Casino Chip Stack with smooth flight interpolation
 */
export function ChipStack3D({
  amount,
  targetPos,
  fromPos,
  maxChips = 28,
  showLabel = false,
  labelPrefix = '$',
}: {
  amount: number;
  targetPos: [number, number, number];
  fromPos?: [number, number, number];
  maxChips?: number;
  showLabel?: boolean;
  labelPrefix?: string;
}) {
  const groupRef = useRef<THREE.Group>(null);
  const initializedRef = useRef(false);

  useEffect(() => {
    if (groupRef.current && fromPos && !initializedRef.current) {
      groupRef.current.position.set(fromPos[0], fromPos[1] + 0.04, fromPos[2]);
      initializedRef.current = true;
    }
  }, [fromPos]);

  useFrame((_, delta) => {
    if (!groupRef.current) return;
    if (!initializedRef.current) {
      groupRef.current.position.set(targetPos[0], targetPos[1], targetPos[2]);
      initializedRef.current = true;
      return;
    }
    const speed = Math.min(1, delta * 9.5);
    groupRef.current.position.x = THREE.MathUtils.lerp(
      groupRef.current.position.x,
      targetPos[0],
      speed
    );
    groupRef.current.position.y = THREE.MathUtils.lerp(
      groupRef.current.position.y,
      targetPos[1],
      speed
    );
    groupRef.current.position.z = THREE.MathUtils.lerp(
      groupRef.current.position.z,
      targetPos[2],
      speed
    );
  });

  const columns = useMemo(() => {
    const groups = decomposeChips(amount, maxChips);
    // Split tall single-denomination piles into neat casino columns of max 10 chips each
    const cols: { spec: ChipSpec; count: number }[] = [];
    for (const g of groups) {
      let rem = g.count;
      while (rem > 0) {
        const take = Math.min(10, rem);
        cols.push({ spec: g.spec, count: take });
        rem -= take;
      }
    }
    return cols;
  }, [amount, maxChips]);

  if (amount <= 0 || columns.length === 0) return null;

  return (
    <group ref={groupRef}>
      {columns.map((col, colIdx) => {
        // Arrange columns in a compact natural honeycomb cluster
        const ringAngle = colIdx * 1.15;
        const ringDist = colIdx === 0 ? 0 : 0.048 * Math.ceil(colIdx / 5);
        const cx =
          columns.length <= 3
            ? (colIdx - (columns.length - 1) / 2) * 0.048
            : Math.cos(ringAngle) * ringDist;
        const cz = columns.length <= 3 ? 0 : Math.sin(ringAngle) * ringDist * 0.75;

        return (
          <group key={`${col.spec.value}_${colIdx}`} position={[cx, 0, cz]}>
            {Array.from({ length: col.count }).map((_, hIdx) => {
              const jitterX = Math.sin(colIdx * 7 + hIdx * 3.1) * 0.0007;
              const jitterZ = Math.cos(colIdx * 5 + hIdx * 2.7) * 0.0007;
              const rotY = ((colIdx * 13 + hIdx * 29) % 360) * (Math.PI / 180);
              return (
                <SingleChipMesh
                  key={hIdx}
                  spec={col.spec}
                  position={[jitterX, 0.0019 + hIdx * 0.00385, jitterZ]}
                  rotationY={rotY}
                />
              );
            })}
          </group>
        );
      })}

      {showLabel && (
        <Html
          position={[0, 0.06, 0]}
          center
          distanceFactor={2.25}
          zIndexRange={[15, 0]}
          style={{ pointerEvents: 'none' }}
        >
          <div
            style={{ background: 'rgba(9, 11, 16, 0.94)' }}
            className="px-2 py-0.5 rounded-full border border-gold-400/65 text-gold-200 font-mono text-[10px] font-semibold shadow whitespace-nowrap"
          >
            {labelPrefix}
            {amount.toLocaleString()}
          </div>
        </Html>
      )}
    </group>
  );
}

/**
 * Animated 3D Playing Card (Thick Cardstock + High-DPI Front & Guilloché Back + Deal Glide + 3D Flip)
 */
function AnimatedCard3D({
  card,
  targetPos,
  targetYaw = 0,
  faceUp,
  folded = false,
  spawnDelayMs = 0,
}: {
  card: Card;
  targetPos: [number, number, number];
  targetYaw?: number;
  faceUp: boolean;
  folded?: boolean;
  spawnDelayMs?: number;
}) {
  const groupRef = useRef<THREE.Group>(null);
  const flipRef = useRef<THREE.Group>(null);
  const readyRef = useRef(spawnDelayMs <= 0);
  const posInitialized = useRef(false);

  const faceTex = useMemo(() => getCardFaceTexture(card), [card]);
  const backTex = useMemo(() => getCardBackTexture(), []);

  useEffect(() => {
    if (spawnDelayMs > 0) {
      readyRef.current = false;
      const t = setTimeout(() => {
        readyRef.current = true;
      }, spawnDelayMs);
      return () => clearTimeout(t);
    }
    readyRef.current = true;
  }, [spawnDelayMs, card.id]);

  useFrame((_, delta) => {
    if (!groupRef.current || !flipRef.current) return;

    if (!posInitialized.current) {
      groupRef.current.position.set(
        DEALER_SHOE_POS[0],
        DEALER_SHOE_POS[1] + 0.02,
        DEALER_SHOE_POS[2]
      );
      groupRef.current.rotation.y = targetYaw + 0.8;
      flipRef.current.rotation.z = faceUp ? 0 : Math.PI;
      posInitialized.current = true;
    }

    if (!readyRef.current) return;

    const dest = folded ? MUCK_PILE_POS : targetPos;
    const speed = Math.min(1, delta * (folded ? 7.5 : 10.5));

    groupRef.current.position.x = THREE.MathUtils.lerp(
      groupRef.current.position.x,
      dest[0],
      speed
    );
    groupRef.current.position.z = THREE.MathUtils.lerp(
      groupRef.current.position.z,
      dest[2],
      speed
    );

    // Subtle arc lift while flying across the felt
    const distRemaining = Math.hypot(
      groupRef.current.position.x - dest[0],
      groupRef.current.position.z - dest[2]
    );
    const flightArc = Math.min(0.06, distRemaining * 0.045);
    groupRef.current.position.y = THREE.MathUtils.lerp(
      groupRef.current.position.y,
      dest[1] + flightArc,
      speed
    );

    groupRef.current.rotation.y = THREE.MathUtils.lerp(
      groupRef.current.rotation.y,
      folded ? targetYaw + 0.45 : targetYaw,
      speed
    );

    // Smooth 3D flip around local Z axis (0 = Face Up, PI = Face Down)
    const desiredFlipZ = faceUp && !folded ? 0 : Math.PI;
    const flipDiff = Math.abs(flipRef.current.rotation.z - desiredFlipZ);
    flipRef.current.rotation.z = THREE.MathUtils.lerp(
      flipRef.current.rotation.z,
      desiredFlipZ,
      Math.min(1, delta * 11)
    );
    // Lift slightly during flip so edges never clip through felt
    flipRef.current.position.y = Math.sin(Math.min(Math.PI, flipDiff)) * 0.032;
  });

  if (folded) {
    // Still render sliding toward muck briefly, shrunk slightly at muck
  }

  return (
    <group ref={groupRef}>
      <group ref={flipRef}>
        <mesh castShadow receiveShadow scale={folded ? 0.85 : 1}>
          <boxGeometry args={[CARD_W, CARD_THICK, CARD_H]} />
          {/* +X, -X: Ivory cardstock edges */}
          <meshStandardMaterial attach="material-0" color="#EFE9DA" roughness={0.5} />
          <meshStandardMaterial attach="material-1" color="#EFE9DA" roughness={0.5} />
          {/* +Y (Top when flipZ=0): High-DPI Matte Linen Card Face (zero specular wash-out under table spotlight!) */}
          <meshStandardMaterial attach="material-2" map={faceTex} color="#EDE7D9" roughness={0.82} metalness={0.0} />
          {/* -Y (Bottom when flipZ=0, Top when flipZ=PI): Luxury Guilloché Card Back */}
          <meshStandardMaterial attach="material-3" map={backTex} roughness={0.55} metalness={0.06} />
          {/* +Z, -Z: Ivory cardstock edges */}
          <meshStandardMaterial attach="material-4" color="#EFE9DA" roughness={0.5} />
          <meshStandardMaterial attach="material-5" color="#EFE9DA" roughness={0.5} />
        </mesh>
      </group>
    </group>
  );
}

/**
 * Realistic Deformable 3D Curved Hole-Card Peeking Component for Human FPV Master Seat!
 * - Default: lies flat face-down on emerald suede felt.
 * - Hover / Hold / Space / E: pins the North (far) edge flat against the felt so opponents see nothing,
 *   while smoothly curling the South (near) half upward along a real 3D differential ribbon curve (~106°),
 *   revealing the crisp inner suit & rank directly toward the player's seated gaze!
 * - Showdown: smoothly flips flat face-up on the felt!
 */
function HumanPeekingCard3D({
  card,
  cardIndex,
  isPeeking,
  isRevealedAtShowdown,
  isFolded,
  onHoverPeek,
}: {
  card: Card;
  cardIndex: 0 | 1;
  isPeeking: boolean;
  isRevealedAtShowdown: boolean;
  isFolded: boolean;
  onHoverPeek: (hovering: boolean) => void;
}) {
  const SEG_X = 10;
  const SEG_Y = 20;

  const groupRef = useRef<THREE.Group>(null);
  const peekProgress = useRef(0);
  const dealProgress = useRef(0);

  const faceTex = useMemo(() => getCardFaceTexture(card), [card]);
  const backTex = useMemo(() => getCardBackTexture(), []);

  // Build two paired subdivided ribbon geometries (back surface + front inner surface offset by 0.6mm)
  const { backGeo, frontGeo } = useMemo(() => {
    const bGeo = new THREE.PlaneGeometry(CARD_W, CARD_H, SEG_X, SEG_Y);
    const fGeo = new THREE.PlaneGeometry(CARD_W, CARD_H, SEG_X, SEG_Y);
    return { backGeo: bGeo, frontGeo: fGeo };
  }, []);

  const restX = cardIndex === 0 ? -0.062 : 0.062;
  const restZ = 0.9;
  const restY = TABLE_HEIGHT + 0.0022;
  const restYaw = cardIndex === 0 ? 0.055 : -0.055;

  useEffect(() => {
    dealProgress.current = 0;
  }, [card.id]);

  useFrame((_, delta) => {
    if (!groupRef.current) return;

    // 1. Deal-in glide from Croupier Shoe
    dealProgress.current = Math.min(1, dealProgress.current + delta * 3.2);
    const easeDeal = 1 - Math.pow(1 - dealProgress.current, 3);

    const destPos = isFolded
      ? MUCK_PILE_POS
      : ([restX, restY, restZ] as [number, number, number]);

    if (dealProgress.current < 1 && !isFolded) {
      groupRef.current.position.x = THREE.MathUtils.lerp(
        DEALER_SHOE_POS[0],
        destPos[0],
        easeDeal
      );
      groupRef.current.position.z = THREE.MathUtils.lerp(
        DEALER_SHOE_POS[2],
        destPos[2],
        easeDeal
      );
      groupRef.current.position.y =
        THREE.MathUtils.lerp(DEALER_SHOE_POS[1], destPos[1], easeDeal) +
        Math.sin(easeDeal * Math.PI) * 0.05;
    } else {
      const s = Math.min(1, delta * 9);
      groupRef.current.position.x = THREE.MathUtils.lerp(
        groupRef.current.position.x,
        destPos[0],
        s
      );
      groupRef.current.position.y = THREE.MathUtils.lerp(
        groupRef.current.position.y,
        destPos[1],
        s
      );
      groupRef.current.position.z = THREE.MathUtils.lerp(
        groupRef.current.position.z,
        destPos[2],
        s
      );
    }

    groupRef.current.rotation.y = THREE.MathUtils.lerp(
      groupRef.current.rotation.y,
      isFolded ? 0.4 : restYaw,
      Math.min(1, delta * 9)
    );

    // 2. If Showdown revealed, show flat face-up; otherwise deform smoothly with peekProgress!
    const targetPeek = isPeeking && !isFolded && !isRevealedAtShowdown ? 1 : 0;
    peekProgress.current = THREE.MathUtils.lerp(
      peekProgress.current,
      targetPeek,
      Math.min(1, delta * 12)
    );

    const p = peekProgress.current;
    const maxCurlAngle = p * 1.62; // ~93 degrees smooth high-reveal casino bend so >68% of card face & pips shine!
    const stepLen = CARD_H / SEG_Y;

    const bPos = backGeo.attributes.position as THREE.BufferAttribute;
    const fPos = frontGeo.attributes.position as THREE.BufferAttribute;

    // Pre-integrate spine curve from s=0 (North pinned edge) to s=1 (South lifted near edge)
    const spineZ: number[] = [0];
    const spineY: number[] = [0];
    const spineAngle: number[] = [0];

    for (let iy = 1; iy <= SEG_Y; iy++) {
      const s = iy / SEG_Y;
      // Only first 10% stays pinned flat on felt, remaining 90% arches smoothly upward!
      const activeS = Math.max(0, (s - 0.08) / 0.92);
      const theta = maxCurlAngle * Math.pow(activeS, 0.82);
      spineAngle.push(theta);
      spineZ.push(spineZ[iy - 1] + stepLen * Math.cos(theta));
      spineY.push(spineY[iy - 1] + stepLen * Math.sin(theta));
    }

    // Center Z offset so pinned North edge sits at -CARD_H / 2
    const zStart = -CARD_H / 2;

    for (let iy = 0; iy <= SEG_Y; iy++) {
      // PlaneGeometry row iy=0 is top (+Y, v=1), row iy=SEG_Y is bottom (-Y, v=0).
      // We map row iy=0 (v=1, top corner index A♠) to spine index SEG_Y (the lifted South near lip!)
      // so when curled up toward the player, the top corner index A♠ is at the top of the lifted flap & 100% upright!
      const spineIdx = SEG_Y - iy;
      const baseZ = zStart + spineZ[spineIdx];
      const baseY = spineY[spineIdx];
      const theta = spineAngle[spineIdx];

      // Upper surface normal (pointing toward back of card when flat, i.e., (-sin(theta), cos(theta)) in YZ)
      const ny = Math.cos(theta);
      const nz = -Math.sin(theta);

      for (let ix = 0; ix <= SEG_X; ix++) {
        const vIdx = iy * (SEG_X + 1) + ix;
        const uNorm = ix / SEG_X - 0.5; // -0.5 .. +0.5
        const x = uNorm * CARD_W;

        // Subtle thumb-corner lift bias on outer corner for organic realism
        const outerBias =
          p *
          0.0045 *
          (spineIdx / SEG_Y) *
          (cardIndex === 0 ? 0.5 - uNorm : 0.5 + uNorm);

        if (isRevealedAtShowdown) {
          // Flat face-up on felt at showdown!
          const flatZ = zStart + (spineIdx / SEG_Y) * CARD_H;
          fPos.setXYZ(vIdx, x, 0.0012, flatZ);
          bPos.setXYZ(vIdx, x, 0.0002, flatZ);
        } else {
          // Back surface (outer shell of curled tent)
          bPos.setXYZ(
            vIdx,
            x,
            baseY + outerBias + ny * 0.0007,
            baseZ + nz * 0.0007
          );
          // Front inner face (facing downward when flat, curling up toward player eyes when peeking!)
          fPos.setXYZ(
            vIdx,
            x,
            baseY + outerBias - ny * 0.0007,
            baseZ - nz * 0.0007
          );
        }
      }
    }

    bPos.needsUpdate = true;
    fPos.needsUpdate = true;
    backGeo.computeVertexNormals();
    frontGeo.computeVertexNormals();
  });

  return (
    <group
      ref={groupRef}
      position={[restX, restY, restZ]}
      onPointerEnter={(e) => {
        e.stopPropagation();
        onHoverPeek(true);
      }}
      onPointerLeave={(e) => {
        e.stopPropagation();
        onHoverPeek(false);
      }}
      onPointerDown={(e) => {
        e.stopPropagation();
        onHoverPeek(true);
      }}
    >
      {/* Card Back Mesh */}
      <mesh geometry={backGeo} castShadow receiveShadow>
        <meshStandardMaterial
          map={backTex}
          roughness={0.36}
          metalness={0.08}
          side={THREE.DoubleSide}
        />
      </mesh>

      {/* Card Inner Face Mesh (crisp warm-ivory cardstock bounce illumination inside the curled tent) */}
      <mesh geometry={frontGeo}>
        <meshStandardMaterial
          map={faceTex}
          emissiveMap={faceTex}
          emissive="#FFFDF6"
          emissiveIntensity={isPeeking && !isRevealedAtShowdown ? 0.68 : 0.12}
          roughness={0.38}
          metalness={0.01}
          side={THREE.DoubleSide}
        />
      </mesh>
    </group>
  );
}

/**
 * 3D Ivory & Gold Dealer Button Puck ("DEALER")
 */
function DealerButtonPuck({ targetPos }: { targetPos: [number, number, number] }) {
  const ref = useRef<THREE.Group>(null);

  useFrame((_, delta) => {
    if (!ref.current) return;
    const s = Math.min(1, delta * 8);
    ref.current.position.x = THREE.MathUtils.lerp(ref.current.position.x, targetPos[0], s);
    ref.current.position.y = THREE.MathUtils.lerp(ref.current.position.y, targetPos[1], s);
    ref.current.position.z = THREE.MathUtils.lerp(ref.current.position.z, targetPos[2], s);
  });

  return (
    <group ref={ref} position={targetPos}>
      <mesh castShadow receiveShadow>
        <cylinderGeometry args={[0.036, 0.036, 0.009, 28]} />
        <meshStandardMaterial color="#D8CFB8" roughness={0.42} metalness={0.08} />
      </mesh>
      <mesh position={[0, 0.0005, 0]}>
        <cylinderGeometry args={[0.037, 0.037, 0.003, 28]} />
        <meshStandardMaterial color="#DFB352" metalness={0.92} roughness={0.18} />
      </mesh>
      <Html
        position={[0, 0.007, 0]}
        transform
        rotation={[-Math.PI / 2, 0, 0]}
        scale={0.035}
        style={{ pointerEvents: 'none' }}
      >
        <div className="font-serif font-bold text-[#14151A] text-xs tracking-widest select-none">
          DEALER
        </div>
      </Html>
    </group>
  );
}

/**
 * Professional 9-Player Monte Carlo Oval Poker Table + Cards + Chips + Dealer Rack
 */
export function PokerTableAndProps({ table }: { table: TableEngineState | null }) {
  const felt = useMemo(() => getEmeraldFeltTextures(), []);
  const walnut = useMemo(() => getWalnutWoodTextures(), []);
  const leatherBump = useMemo(() => getLeatherBumpTexture(), []);
  const cardBack = useMemo(() => getCardBackTexture(), []);

  const isPeekingCards = useGameStore((s) => s.isPeekingCards);
  const setPeekingCards = useGameStore((s) => s.setPeekingCards);

  // Uniform-thickness elliptical curves for Padded Calfskin Rail & Carved Burr-Walnut Outer Rim
  const { leatherRailGeo, walnutRimGeo, brassInlayGeo } = useMemo(() => {
    const makeOvalTube = (rx: number, rz: number, y: number, tubeRad: number) => {
      const pts: THREE.Vector3[] = [];
      const N = 64;
      for (let i = 0; i < N; i++) {
        const a = (i / N) * Math.PI * 2;
        pts.push(new THREE.Vector3(Math.cos(a) * rx, y, Math.sin(a) * rz));
      }
      const curve = new THREE.CatmullRomCurve3(pts, true);
      return new THREE.TubeGeometry(curve, 96, tubeRad, 20, true);
    };

    return {
      leatherRailGeo: makeOvalTube(RAIL_RX, RAIL_RZ, TABLE_HEIGHT + 0.032, 0.095),
      walnutRimGeo: makeOvalTube(FELT_RX + 0.075, FELT_RZ + 0.075, TABLE_HEIGHT + 0.008, 0.085),
      brassInlayGeo: makeOvalTube(FELT_RX + 0.14, FELT_RZ + 0.14, TABLE_HEIGHT + 0.025, 0.011),
    };
  }, []);

  const dealerSlot = table ? table.players[table.dealerSeat]?.totalSeatSlot ?? 0 : 0;
  const dealerPuckPos = SEAT_TRANSFORMS[dealerSlot].dealerButtonPos;

  return (
    <group>
      {/* 1. Twin Sculpted Burr-Walnut & Brushed-Brass Table Pedestals */}
      {[-0.92, 0.92].map((px, idx) => (
        <group key={idx} position={[px, 0, 0]}>
          {/* Tiered Plinth on Carpet */}
          <mesh position={[0, 0.05, 0]} castShadow receiveShadow>
            <cylinderGeometry args={[0.42, 0.48, 0.1, 24]} />
            <meshStandardMaterial map={walnut.map} roughness={0.3} />
          </mesh>
          <mesh position={[0, 0.11, 0]}>
            <cylinderGeometry args={[0.38, 0.41, 0.03, 24]} />
            <meshStandardMaterial color="#DFB352" metalness={0.9} roughness={0.2} />
          </mesh>
          {/* Fluted Walnut Urn Column */}
          <mesh position={[0, 0.41, 0]} castShadow>
            <cylinderGeometry args={[0.21, 0.28, 0.58, 20]} />
            <meshStandardMaterial
              map={walnut.map}
              bumpMap={walnut.bumpMap}
              bumpScale={0.006}
              roughness={0.32}
            />
          </mesh>
          <mesh position={[0, 0.69, 0]}>
            <cylinderGeometry args={[0.34, 0.22, 0.06, 20]} />
            <meshStandardMaterial color="#D6A94A" metalness={0.88} roughness={0.22} />
          </mesh>
        </group>
      ))}
      {/* Central Brass Stretcher Beam */}
      <mesh position={[0, 0.24, 0]} rotation={[0, 0, Math.PI / 2]} castShadow>
        <cylinderGeometry args={[0.045, 0.045, 1.85, 16]} />
        <meshStandardMaterial color="#DFB352" metalness={0.9} roughness={0.22} />
      </mesh>

      {/* Solid Under-Table Apron Subframe */}
      <mesh
        position={[0, TABLE_HEIGHT - 0.042, 0]}
        scale={[RAIL_RX * 0.96, 1, RAIL_RZ * 0.96]}
        castShadow
      >
        <cylinderGeometry args={[1, 0.96, 0.08, 64]} />
        <meshStandardMaterial map={walnut.map} roughness={0.34} />
      </mesh>

      {/* 2. Deep Emerald Suede Playing Surface (y = 0.78m) */}
      <mesh
        position={[0, TABLE_HEIGHT, 0]}
        rotation={[-Math.PI / 2, 0, 0]}
        scale={[FELT_RX, FELT_RZ, 1]}
        receiveShadow
      >
        <circleGeometry args={[1.02, 72]} />
        <meshStandardMaterial
          map={felt.map}
          bumpMap={felt.bumpMap}
          bumpScale={0.004}
          roughness={0.84}
          metalness={0.02}
        />
      </mesh>

      {/* 3. Carved Burr-Walnut Inner Racetrack Rim & Brushed Brass Accent Ring */}
      <mesh geometry={walnutRimGeo} castShadow receiveShadow>
        <meshStandardMaterial
          map={walnut.map}
          bumpMap={walnut.bumpMap}
          bumpScale={0.005}
          roughness={0.26}
          metalness={0.08}
        />
      </mesh>
      <mesh geometry={brassInlayGeo}>
        <meshStandardMaterial color="#E2B757" metalness={0.92} roughness={0.18} />
      </mesh>

      {/* 4. Plush Quilted Black Calfskin Leather Padded Armrest Rail */}
      <mesh geometry={leatherRailGeo} castShadow receiveShadow>
        <meshStandardMaterial
          color="#131317"
          bumpMap={leatherBump}
          bumpScale={0.0045}
          roughness={0.38}
          metalness={0.08}
        />
      </mesh>

      {/* 5. Nine Recessed Brushed-Brass Cup Holders + VIP Crystal Whiskey Glass at Master Seat */}
      {SEAT_TRANSFORMS.map((st) => (
        <group key={st.slot} position={st.cupHolderPos}>
          <mesh>
            <cylinderGeometry args={[0.044, 0.042, 0.016, 20]} />
            <meshStandardMaterial color="#E2B757" metalness={0.92} roughness={0.18} />
          </mesh>
          <mesh position={[0, 0.005, 0]}>
            <cylinderGeometry args={[0.036, 0.036, 0.012, 20]} />
            <meshStandardMaterial color="#1A150E" roughness={0.3} metalness={0.7} />
          </mesh>
          {/* Crystal Old-Fashioned Whiskey Glass at Human Master Seat & Seat 4 */}
          {(st.slot === 0 || st.slot === 4) && (
            <group position={[0, 0.045, 0]}>
              <mesh castShadow>
                <cylinderGeometry args={[0.032, 0.029, 0.075, 16]} />
                <meshPhysicalMaterial
                  color="#FFF9EE"
                  roughness={0.06}
                  transmission={0.82}
                  transparent
                  opacity={0.75}
                />
              </mesh>
              {/* Golden Single-Malt Scotch inside glass */}
              <mesh position={[0, -0.012, 0]}>
                <cylinderGeometry args={[0.028, 0.026, 0.038, 14]} />
                <meshStandardMaterial
                  color="#C86D19"
                  emissive="#7A3B06"
                  emissiveIntensity={0.35}
                  roughness={0.1}
                />
              </mesh>
            </group>
          )}
        </group>
      ))}

      {/* 6. House Croupier's Inlaid Brushed-Brass 6-Tube Chip Rack & Crystal Card Shoe at North */}
      <group position={[0, TABLE_HEIGHT + 0.012, -1.03]}>
        <mesh castShadow receiveShadow>
          <boxGeometry args={[0.52, 0.024, 0.16]} />
          <meshStandardMaterial color="#D6A94A" metalness={0.9} roughness={0.22} />
        </mesh>
        {[-0.2, -0.12, -0.04, 0.04, 0.12, 0.2].map((rx, i) => (
          <mesh key={i} position={[rx, 0.014, 0]} rotation={[Math.PI / 2, 0, 0]}>
            <cylinderGeometry args={[0.022, 0.022, 0.13, 14]} />
            <meshStandardMaterial
              color={['#171920', '#4B256D', '#D49E2A', '#185A37', '#A81F27', '#6E1727'][i]}
              roughness={0.35}
            />
          </mesh>
        ))}
      </group>

      {/* Crystal & Walnut Card Dealing Shoe */}
      <group position={DEALER_SHOE_POS} rotation={[0, -0.35, 0]}>
        <mesh castShadow>
          <boxGeometry args={[0.12, 0.055, 0.19]} />
          <meshStandardMaterial map={walnut.map} roughness={0.26} />
        </mesh>
        <mesh position={[0, 0.029, 0.02]}>
          <boxGeometry args={[0.092, 0.022, 0.132]} />
          <meshStandardMaterial map={cardBack} roughness={0.35} />
        </mesh>
      </group>

      {/* Interactive Invisible Hit-Pad over Human Hole Cards Area for Extra-Easy Hover/Touch Peeking */}
      {table && table.players[0]?.holeCards.length === 2 && table.players[0].status !== 'folded' && (
        <mesh
          position={[0, TABLE_HEIGHT + 0.025, 0.88]}
          onPointerEnter={() => setPeekingCards(true)}
          onPointerLeave={() => setPeekingCards(false)}
          onPointerDown={() => setPeekingCards(true)}
          onPointerUp={() => setPeekingCards(false)}
        >
          <boxGeometry args={[0.29, 0.08, 0.2]} />
          <meshBasicMaterial transparent opacity={0} depthWrite={false} />
        </mesh>
      )}

      {/* === LIVE POKER HAND PROPS (Cards, Chips, Pots, Burn Pile, Dealer Button) === */}
      {table && (
        <>
          {/* Physical 3D Dealer Button Puck */}
          <DealerButtonPuck targetPos={dealerPuckPos} />

          {/* Burn Cards Stack face-down beside Croupier Rack (WSOP Burn Card Rule V.2) */}
          {table.burnCards.map((bc, idx) => (
            <AnimatedCard3D
              key={`burn_${bc.id}_${idx}`}
              card={bc}
              targetPos={[
                BURN_PILE_POS[0] + idx * 0.006,
                BURN_PILE_POS[1] + idx * 0.002,
                BURN_PILE_POS[2] + idx * 0.004,
              ]}
              targetYaw={0.18 + idx * 0.06}
              faceUp={false}
            />
          ))}

          {/* 5 Community Cards aligned inside the 5 Gold Foil Center Frames */}
          {table.communityCards.map((cc, idx) => {
            const spacing = 0.118;
            const cx = (idx - 2) * spacing;
            return (
              <AnimatedCard3D
                key={`board_${table.handNumber}_${cc.id}`}
                card={cc}
                targetPos={[cx, TABLE_HEIGHT + 0.0022, 0.02]}
                targetYaw={0}
                faceUp={true}
                spawnDelayMs={idx < 3 ? idx * 120 : 40}
              />
            );
          })}

          {/* Central Main Pot & Side Pots Chip Piles */}
          {(() => {
            const streetBetsSum = table.players.reduce((s, p) => s + p.betThisStreet, 0);
            // Gathered pot from completed streets (plus full pot at showdown before next hand)
            const gatheredSlices = table.pots;
            const totalCommitted = table.players.reduce((s, p) => s + p.totalCommitted, 0);
            const gatheredTotal = Math.max(0, totalCommitted - streetBetsSum);

            if (table.street === 'showdown' && table.showdown) {
              // At showdown, fly awarded pot stacks directly toward each winner's seat!
              return table.showdown.awards.flatMap((award, aIdx) =>
                award.winners.map((w, wIdx) => {
                  const winnerPlayer = table.players.find((p) => p.id === w.playerId);
                  const slot = winnerPlayer?.totalSeatSlot ?? 0;
                  const winDest = SEAT_TRANSFORMS[slot].betPos;
                  return (
                    <ChipStack3D
                      key={`win_${table.handNumber}_${aIdx}_${wIdx}`}
                      amount={w.share}
                      fromPos={[0, TABLE_HEIGHT + 0.004, -0.22]}
                      targetPos={[winDest[0], TABLE_HEIGHT + 0.003, winDest[2]]}
                      showLabel
                      labelPrefix={`赢 +$`}
                    />
                  );
                })
              );
            }

            if (gatheredTotal <= 0) return null;

            // Show separate Main Pot & Side Pot 3D chip stacks when multi-way side pots exist!
            if (gatheredSlices.length > 1 && streetBetsSum === 0) {
              return gatheredSlices.map((pot, pIdx) => {
                const px = (pIdx - (gatheredSlices.length - 1) / 2) * 0.22;
                return (
                  <ChipStack3D
                    key={`pot_${table.handNumber}_${pot.id}`}
                    amount={pot.amount}
                    targetPos={[px, TABLE_HEIGHT + 0.0025, -0.22]}
                    showLabel
                    labelPrefix={`${pot.label} $`}
                  />
                );
              });
            }

            return (
              <ChipStack3D
                key={`pot_center_${table.handNumber}`}
                amount={gatheredTotal}
                targetPos={[0, TABLE_HEIGHT + 0.0025, -0.22]}
                showLabel
                labelPrefix="底池 $"
              />
            );
          })()}

          {/* Per-Player Bankroll Chip Stacks, Current Street Bets & Hole Cards */}
          {table.players.map((player) => {
            const st = SEAT_TRANSFORMS[player.totalSeatSlot];
            const isShowdownRevealed =
              player.cardsRevealed &&
              (!table.showdown ||
                table.showdown.revealedPlayerIds.includes(player.id) ||
                table.isAllInRunout);

            return (
              <group key={player.id}>
                {/* Player's Main Bankroll 3D Chip Stack (Human stack amount is in bottom-left HUD, so no giant 3D bubble blocking cards!) */}
                {player.chips > 0 && (
                  <ChipStack3D
                    amount={player.chips}
                    targetPos={st.chipStackPos}
                    maxChips={30}
                    showLabel={false}
                  />
                )}

                {/* Player's Current Street Wager 3D Chip Stack flying out from their bankroll */}
                {player.betThisStreet > 0 && (
                  <ChipStack3D
                    key={`bet_${table.handNumber}_${table.street}_${player.id}`}
                    amount={player.betThisStreet}
                    fromPos={st.chipStackPos}
                    targetPos={st.betPos}
                    maxChips={16}
                    showLabel
                  />
                )}

                {/* Hole Cards */}
                {player.isHuman ? (
                  player.holeCards.map((hc, cIdx) => (
                    <HumanPeekingCard3D
                      key={`human_hc_${table.handNumber}_${hc.id}`}
                      card={hc}
                      cardIndex={cIdx as 0 | 1}
                      isPeeking={isPeekingCards}
                      isRevealedAtShowdown={isShowdownRevealed}
                      isFolded={player.status === 'folded'}
                      onHoverPeek={setPeekingCards}
                    />
                  ))
                ) : (
                  player.holeCards.map((hc, cIdx) => {
                    // Offset the 2 hole cards slightly along the seat's tangent
                    const tangX = Math.sin(st.angleRad);
                    const tangZ = -Math.cos(st.angleRad);
                    const offset = (cIdx === 0 ? -1 : 1) * 0.048;
                    const cardPos: [number, number, number] = [
                      st.holeCardsPos[0] + tangX * offset,
                      st.holeCardsPos[1] + cIdx * 0.0008,
                      st.holeCardsPos[2] + tangZ * offset,
                    ];

                    return (
                      <AnimatedCard3D
                        key={`ai_hc_${table.handNumber}_${player.id}_${hc.id}`}
                        card={hc}
                        targetPos={cardPos}
                        targetYaw={st.facingYaw + (cIdx === 0 ? 0.08 : -0.08)}
                        faceUp={isShowdownRevealed}
                        folded={player.status === 'folded'}
                        spawnDelayMs={player.seatIndex * 70 + cIdx * 90}
                      />
                    );
                  })
                )}
              </group>
            );
          })}
        </>
      )}
    </group>
  );
}
