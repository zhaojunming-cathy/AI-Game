import { Html } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing';
import { Suspense, useEffect, useMemo, useState } from 'react';
import * as THREE from 'three';
import { createInitialPlayers, getBalancedTableSlots } from '../poker/engine';
import { PlayerState } from '../poker/types';
import { useGameStore } from '../store/gameStore';
import { LuxuryArmchair, SeatedAiCharacter, StandingHouseDealer } from './Characters';
import { FpvCameraRig } from './FpvCameraRig';
import { GrandCasinoHall } from './GrandCasinoHall';
import { PokerTableAndProps } from './PokerTableAndProps';
import { AssetStreamingBadge, SceneAssetBoundary } from './SceneAssetBoundary';
import { SEAT_TRANSFORMS } from './tableLayout';

/**
 * Lightweight luxury seat nameplate shown above an armchair during the 1-3s while that seat's 3D GLB streams in.
 */
function SeatStreamingPlaceholder({ player }: { player: PlayerState }) {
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
            <span className="text-gold-400/80 animate-pulse">入座中...</span>
          </div>
        </div>
      </Html>
    </group>
  );
}

// Camera-FOV priority order: front-center seats directly in default camera view (3, 6, 4, 5) load first!
const SLOT_CAMERA_PRIORITY: Record<number, number> = {
  3: 1,
  6: 2,
  4: 3,
  5: 4,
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
 * Lives natively INSIDE the R3F `<Canvas>` reconciler so state updates never cross reconciler roots,
 * AND includes a deterministic wave timer so front-view characters start streaming within 350ms
 * and remaining seats unlock every 1.4s (or faster as seats finish), guaranteeing zero stall!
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
    }, 1500);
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
        if (!prioritizedIds.has(ai.id)) {
          return <SeatStreamingPlaceholder key={ai.id} player={ai} />;
        }
        return (
          <SceneAssetBoundary key={ai.id} fallback={<SeatStreamingPlaceholder player={ai} />}>
            <Suspense fallback={<SeatStreamingPlaceholder player={ai} />}>
              <SeatedAiCharacter
                player={ai}
                isActing={actingSeat !== null ? actingSeat === ai.seatIndex : false}
                isDealer={dealerSeat !== null ? dealerSeat === ai.seatIndex : false}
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

        {/* 36m × 46m × 16.8m Monte Carlo Royal VIP Casino Hall (Procedural — renders immediately on Frame 1!) */}
        <GrandCasinoHall />

        {/* 9-Player Oval Poker Table, Cards, Multi-Denom 3D Chips & Card-Peeking (Procedural — renders immediately!) */}
        <PokerTableAndProps table={table} />

        {/* Standing House Croupier (0.71 MB) */}
        <SceneAssetBoundary>
          <Suspense fallback={null}>
            <StandingHouseDealer actingSeatSlot={actingSlot} dealTriggerKey={streetKey} />
          </Suspense>
        </SceneAssetBoundary>

        {/* High-Back Carved Leather VIP Armchairs (0.60 MB) */}
        <SceneAssetBoundary>
          <Suspense fallback={null}>
            {SEAT_TRANSFORMS.map((st) => {
              if (st.slot === 0) return null;
              const isSeatActive = activeSlots.includes(st.slot);
              if (!isSeatActive) return null;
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

        {/* Native-R3F wave-prioritized Seated AI Opponents (front-FOV seats 3 & 6 stream immediately!) */}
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
