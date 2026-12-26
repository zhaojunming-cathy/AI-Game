import { Canvas } from '@react-three/fiber';
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing';
import { Suspense, useEffect, useMemo, useState } from 'react';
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

// Camera-FOV priority order: front-center seats directly in default camera view (4, 5, 3, 6) upgrade to HD GLB first!
const SLOT_CAMERA_PRIORITY: Record<number, number> = {
  4: 1,
  5: 2,
  3: 3,
  6: 4,
  2: 5,
  7: 6,
  1: 7,
  8: 8,
};

function SuspenseWaveSignal({ onResolved }: { onResolved: () => void }) {
  useEffect(() => {
    onResolved();
  }, [onResolved]);
  return null;
}

/**
 * Renders 100% visible 3D sculpted VIP opponents on Frame 1 (`FallbackSeatedVip`), while progressively
 * streaming and upgrading each seat in camera-FOV priority order to its 54-bone photogrammetry `.glb` model!
 */
function ProgressiveSeatedOpponents({
  aiSeats,
  actingSeat,
  dealerSeat,
  actingSlot,
  streetKey,
  winnerIds,
}: {
  aiSeats: PlayerState[];
  actingSeat: number | null;
  dealerSeat: number | null;
  actingSlot: number | null;
  streetKey: string;
  winnerIds: Set<string>;
}) {
  const [unlockedCount, setUnlockedCount] = useState(2);

  useEffect(() => {
    if (unlockedCount >= 9) return;
    const timer = window.setInterval(() => {
      setUnlockedCount((c) => (c >= 9 ? 9 : c + 2));
    }, 1200);
    return () => window.clearInterval(timer);
  }, [unlockedCount]);

  const prioritizedIds = useMemo(() => {
    const sorted = [...aiSeats].sort(
      (a, b) =>
        (SLOT_CAMERA_PRIORITY[a.totalSeatSlot] ?? 99) -
        (SLOT_CAMERA_PRIORITY[b.totalSeatSlot] ?? 99)
    );
    return new Set(sorted.slice(0, unlockedCount).map((p) => p.id));
  }, [aiSeats, unlockedCount]);

  return (
    <>
      {aiSeats.map((ai) => {
        const isActing = actingSeat !== null ? actingSeat === ai.seatIndex : false;
        const isDealer = dealerSeat !== null ? dealerSeat === ai.seatIndex : false;
        const fallbackNode = (
          <FallbackSeatedVip player={ai} isActing={isActing} isDealer={isDealer} />
        );

        if (!prioritizedIds.has(ai.id)) {
          return <group key={ai.id}>{fallbackNode}</group>;
        }
        return (
          <SceneAssetBoundary key={ai.id} fallback={fallbackNode}>
            <Suspense fallback={fallbackNode}>
              <SeatedAiCharacter
                player={ai}
                isActing={isActing}
                isDealer={isDealer}
                actingSeatSlot={actingSlot}
                streetKey={streetKey}
                isWinner={winnerIds.has(ai.id)}
              />
              <SuspenseWaveSignal
                onResolved={() => setUnlockedCount((c) => (c >= 9 ? 9 : c + 1))}
              />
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

        {/* Standing House Croupier (Instant 3D figure on Frame 1 -> upgrades seamlessly to HD `dealer.glb`) */}
        <SceneAssetBoundary fallback={<FallbackStandingDealer />}>
          <Suspense fallback={<FallbackStandingDealer />}>
            <StandingHouseDealer actingSeatSlot={actingSlot} dealTriggerKey={streetKey} />
          </Suspense>
        </SceneAssetBoundary>

        {/* High-Back Carved Leather VIP Armchairs (Instant 3D armchairs on Frame 1 -> upgrades to HD `vip_armchair.glb`) */}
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
          </Suspense>
        </SceneAssetBoundary>

        {/* Seated DeepSeek AI Opponents (Instant 3D persona figures on Frame 1 -> upgrades wave-by-wave to 54-bone HD `.glb`s) */}
        <ProgressiveSeatedOpponents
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
