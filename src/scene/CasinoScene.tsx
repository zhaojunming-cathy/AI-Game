import { Html } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing';
import { Suspense, useCallback, useEffect, useMemo, useState } from 'react';
import * as THREE from 'three';
import { createInitialPlayers, getBalancedTableSlots } from '../poker/engine';
import { PlayerState } from '../poker/types';
import { useGameStore } from '../store/gameStore';
import {
  FallbackArmchair,
  FallbackSeatedVip,
  FallbackStandingDealer,
} from './CharacterFallbacks';
import { LuxuryArmchair, SeatedAiCharacter, StandingHouseDealer } from './Characters';
import { FpvCameraRig } from './FpvCameraRig';
import { GrandCasinoHall } from './GrandCasinoHall';
import { PokerTableAndProps } from './PokerTableAndProps';
import { AssetStreamingBadge, SceneAssetBoundary } from './SceneAssetBoundary';
import { SEAT_TRANSFORMS } from './tableLayout';

// Camera-FOV priority order: front-center seats directly in default camera view (4, 5, 3, 6) stream first!
const SLOT_CAMERA_PRIORITY: Record<number, number> = {
  4: 1,
  5: 2,
  3: 3,
  6: 4,
  7: 5,
  2: 6,
  1: 7,
  8: 8,
};

function SuspenseResolveSignal({ id, onResolved }: { id: string; onResolved: (id: string) => void }) {
  useEffect(() => {
    onResolved(id);
  }, [id, onResolved]);
  return null;
}

/**
 * Clean luxury floating seat nameplate displayed above the leather armchair during the few seconds
 * before that seat's photogrammetry 3D `.glb` finishes streaming in.
 */
function SeatNameplatePlaceholder({ player }: { player: PlayerState }) {
  const seat = SEAT_TRANSFORMS[player.totalSeatSlot];
  if (!seat) return null;
  return (
    <group position={seat.characterPos} rotation={[0, seat.facingYaw, 0]}>
      <Html
        position={[0, player.totalSeatSlot % 2 === 0 ? 1.62 : 1.54, 0.04]}
        center
        distanceFactor={2.15}
        zIndexRange={[18, 0]}
        style={{ pointerEvents: 'none' }}
      >
        <div
          style={{ background: 'rgba(10, 12, 17, 0.92)' }}
          className="px-2.5 py-1 rounded-xl border border-gold-500/40 shadow-lg select-none whitespace-nowrap"
        >
          <div className="flex items-center gap-1.5">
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
            <span className="text-gold-400/80 animate-pulse">贵宾入座中...</span>
          </div>
        </div>
      </Html>
    </group>
  );
}

/**
 * Native-R3F sequential bandwidth scheduler:
 * - Waits for `dealer.glb` (0.88MB) + `vip_armchair.glb` (0.49MB) to finish first (or 8s safety fallback),
 *   then streams seated photogrammetry VIP models **1-by-1 in strict camera-FOV priority order** (`slot 4` -> `slot 5` -> `slot 3` -> `slot 6`...),
 *   giving each character 100% of available HTTP/2 bandwidth so front-row humans appear in seconds even on slow networks!
 */
function SequentialSceneCharacters({
  activeSlots,
  aiSeats,
  actingSeat,
  dealerSeat,
  actingSlot,
  streetKey,
  winnerIds,
}: {
  activeSlots: number[];
  aiSeats: PlayerState[];
  actingSeat: number | null;
  dealerSeat: number | null;
  actingSlot: number | null;
  streetKey: string;
  winnerIds: Set<string>;
}) {
  const [doneSet, setDoneSet] = useState<Record<string, boolean>>({});
  const [safetyUnlocked, setSafetyUnlocked] = useState(0);

  const markDone = useCallback((key: string) => {
    setDoneSet((prev) => (prev[key] ? prev : { ...prev, [key]: true }));
  }, []);

  // Generous 22s per-wave safety timer so even if one request stalls indefinitely, subsequent seats never block forever
  useEffect(() => {
    if (safetyUnlocked >= 10) return;
    const timer = window.setInterval(() => {
      setSafetyUnlocked((n) => (n >= 10 ? 10 : n + 1));
    }, 22000);
    return () => window.clearInterval(timer);
  }, [safetyUnlocked]);

  const coreReady = Boolean((doneSet.__dealer && doneSet.__chair) || safetyUnlocked >= 1);

  const allowedIds = useMemo(() => {
    const allowed = new Set<string>();
    if (!coreReady) return allowed;

    const sorted = [...aiSeats].sort(
      (a, b) =>
        (SLOT_CAMERA_PRIORITY[a.totalSeatSlot] ?? 99) -
        (SLOT_CAMERA_PRIORITY[b.totalSeatSlot] ?? 99)
    );

    // Allow all already-loaded seats PLUS 1 active downloading seat (plus any safety-unlocked wave)
    const maxInFlight = 1 + Math.max(0, safetyUnlocked - 1);
    let inFlight = 0;
    for (const ai of sorted) {
      const pid = ai.persona?.id ?? ai.id;
      if (doneSet[pid]) {
        allowed.add(ai.id);
      } else if (inFlight < maxInFlight) {
        allowed.add(ai.id);
        inFlight++;
      }
    }
    return allowed;
  }, [aiSeats, coreReady, doneSet, safetyUnlocked]);

  const fallbackChairs = (
    <>
      {SEAT_TRANSFORMS.map((st) => {
        if (st.slot === 0 || !activeSlots.includes(st.slot)) return null;
        return (
          <FallbackArmchair
            key={`fchair_${st.slot}`}
            position={st.chairPos}
            rotationY={st.facingYaw}
          />
        );
      })}
    </>
  );

  return (
    <>
      {/* Stage 0a: Standing House Croupier (0.88 MB pure glTF 2.0) */}
      <SceneAssetBoundary fallback={<FallbackStandingDealer />}>
        <Suspense fallback={null}>
          <StandingHouseDealer actingSeatSlot={actingSlot} dealTriggerKey={streetKey} />
          <SuspenseResolveSignal id="__dealer" onResolved={markDone} />
        </Suspense>
      </SceneAssetBoundary>

      {/* Stage 0b: High-Back Carved Leather VIP Armchairs (0.49 MB pure glTF 2.0, instant walnut/leather fallback on Frame 1) */}
      <SceneAssetBoundary fallback={fallbackChairs}>
        <Suspense fallback={fallbackChairs}>
          {SEAT_TRANSFORMS.map((st) => {
            if (st.slot === 0 || !activeSlots.includes(st.slot)) return null;
            return (
              <LuxuryArmchair
                key={`chair_${st.slot}`}
                position={st.chairPos}
                rotationY={st.facingYaw}
                occupied={true}
              />
            );
          })}
          <SuspenseResolveSignal id="__chair" onResolved={markDone} />
        </Suspense>
      </SceneAssetBoundary>

      {/* Stage 1+: Seated Photogrammetry VIP AI Opponents (1-by-1 dedicated bandwidth in camera-FOV order!) */}
      {aiSeats.map((ai) => {
        const pid = ai.persona?.id ?? ai.id;
        const isActing = actingSeat !== null ? actingSeat === ai.seatIndex : false;
        const isDealer = dealerSeat !== null ? dealerSeat === ai.seatIndex : false;
        const placeholder = <SeatNameplatePlaceholder player={ai} />;

        if (!allowedIds.has(ai.id)) {
          return <group key={ai.id}>{placeholder}</group>;
        }

        return (
          <SceneAssetBoundary
            key={ai.id}
            fallback={<FallbackSeatedVip player={ai} isActing={isActing} isDealer={isDealer} />}
          >
            <Suspense fallback={placeholder}>
              <SeatedAiCharacter
                player={ai}
                isActing={isActing}
                isDealer={isDealer}
                actingSeatSlot={actingSlot}
                streetKey={streetKey}
                isWinner={winnerIds.has(ai.id)}
              />
              <SuspenseResolveSignal id={pid} onResolved={markDone} />
            </Suspense>
          </SceneAssetBoundary>
        );
      })}
    </>
  );
}

export function CasinoScene() {
  const table = useGameStore((s) => s.table);
  const config = useGameStore((s) => s.config);

  const previewPlayers = useMemo(() => createInitialPlayers(config), [config]);
  const displayPlayers = table ? table.players : previewPlayers;

  const activeSlots = table
    ? table.players.map((p) => p.totalSeatSlot)
    : getBalancedTableSlots(config.aiCount);

  const actingSlot =
    table && table.actingSeat !== null
      ? table.players[table.actingSeat]?.totalSeatSlot ?? null
      : null;

  const streetKey = table ? `${table.handNumber}_${table.street}_${table.communityCards.length}` : 'lobby';

  const winnerIds = useMemo(() => {
    const ids = new Set<string>();
    if (table?.street === 'showdown' && table.showdown) {
      for (const aw of table.showdown.awards) {
        for (const w of aw.winners) {
          ids.add(w.playerId);
        }
      }
    }
    return ids;
  }, [table?.street, table?.showdown]);

  const aiSeats = useMemo(
    () => displayPlayers.filter((p) => !p.isHuman && p.status !== 'out'),
    [displayPlayers]
  );

  return (
    <div className="fixed inset-0 w-full h-full">
      <Canvas
        shadows
        dpr={[1, 2]}
        camera={{ fov: 56, near: 0.04, far: 90, position: [0, 1.46, 1.78] }}
        gl={{
          antialias: true,
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.0,
        }}
      >
        <FpvCameraRig />

        {/* 36m × 46m × 16.8m Monte Carlo Royal VIP Casino Hall (Renders immediately on Frame 1!) */}
        <GrandCasinoHall />

        {/* 9-Player Oval Poker Table, Cards, Multi-Denom 3D Chips & Card-Peeking (Renders immediately!) */}
        <PokerTableAndProps table={table} />

        {/* Dedicated-bandwidth 1-by-1 Photogrammetry Character & Armchair Scheduler */}
        <SequentialSceneCharacters
          activeSlots={activeSlots}
          aiSeats={aiSeats}
          actingSeat={table ? table.actingSeat : null}
          dealerSeat={table ? table.dealerSeat : null}
          actingSlot={actingSlot}
          streetKey={streetKey}
          winnerIds={winnerIds}
        />

        {/* Subtle Cinematic Chandelier & Candlelight Bloom + Vignette */}
        <EffectComposer multisampling={4}>
          <Bloom
            intensity={0.24}
            luminanceThreshold={1.15}
            luminanceSmoothing={0.35}
            mipmapBlur
          />
          <Vignette eskil={false} offset={0.2} darkness={0.42} />
        </EffectComposer>
      </Canvas>

      <AssetStreamingBadge />
    </div>
  );
}
