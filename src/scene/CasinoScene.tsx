import { Html } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing';
import { Suspense, useMemo } from 'react';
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

// Camera-FOV priority order passed directly to the 256KB chunk scheduler:
// Dealer & Armchairs = priority 0; front-center seats (4, 5) = 1, 2; upper-front (3, 6) = 3, 4; wing seats = 5..8!
const SLOT_STREAM_PRIORITY: Record<number, number> = {
  4: 1,
  5: 2,
  3: 3,
  6: 4,
  7: 5,
  2: 6,
  1: 7,
  8: 8,
};

/**
 * Clean luxury floating seat nameplate displayed above the leather armchair during the few seconds
 * while that seat's 256KB gzip chunks stream in.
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

        {/* Standing House Croupier (Priority 0: 2 x 205KB gzip chunks = 0.41MB total!) */}
        <SceneAssetBoundary fallback={<FallbackStandingDealer />}>
          <Suspense fallback={null}>
            <StandingHouseDealer actingSeatSlot={actingSlot} dealTriggerKey={streetKey} />
          </Suspense>
        </SceneAssetBoundary>

        {/* High-Back Carved Leather VIP Armchairs (Priority 0: 2 x 135KB gzip chunks = 0.27MB total!) */}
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

        {/* Seated Photogrammetry DeepSeek AI Opponents (Priority 1..8: 256KB gzip chunks with 6x auto-retry!) */}
        {aiSeats.map((ai) => {
          const isActing = table ? table.actingSeat === ai.seatIndex : false;
          const isDealer = table ? table.dealerSeat === ai.seatIndex : false;
          const prio = SLOT_STREAM_PRIORITY[ai.totalSeatSlot] ?? 8;

          return (
            <SceneAssetBoundary
              key={ai.id}
              fallback={<FallbackSeatedVip player={ai} isActing={isActing} isDealer={isDealer} />}
            >
              <Suspense fallback={<SeatNameplatePlaceholder player={ai} />}>
                <SeatedAiCharacter
                  player={ai}
                  isActing={isActing}
                  isDealer={isDealer}
                  actingSeatSlot={actingSlot}
                  streetKey={streetKey}
                  isWinner={winnerIds.has(ai.id)}
                  streamPriority={prio}
                />
              </Suspense>
            </SceneAssetBoundary>
          );
        })}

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
