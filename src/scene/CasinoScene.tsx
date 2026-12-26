import { Canvas } from '@react-three/fiber';
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing';
import { Suspense, useMemo } from 'react';
import * as THREE from 'three';
import { createInitialPlayers, getBalancedTableSlots } from '../poker/engine';
import { useGameStore } from '../store/gameStore';
import { LuxuryArmchair, SeatedAiCharacter, StandingHouseDealer } from './Characters';
import { FpvCameraRig } from './FpvCameraRig';
import { GrandCasinoHall } from './GrandCasinoHall';
import { PokerTableAndProps } from './PokerTableAndProps';
import { AssetStreamingBadge, SceneAssetBoundary } from './SceneAssetBoundary';
import { SEAT_TRANSFORMS } from './tableLayout';

export function CasinoScene() {
  const table = useGameStore((s) => s.table);
  const config = useGameStore((s) => s.config);

  // Dynamically preview seated AI opponents in 3D space even while adjusting 1..8 count in Setup Modal!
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

        {/* Standing House Croupier at North Cutout (independent async boundary) */}
        <SceneAssetBoundary>
          <Suspense fallback={null}>
            <StandingHouseDealer actingSeatSlot={actingSlot} dealTriggerKey={streetKey} />
          </Suspense>
        </SceneAssetBoundary>

        {/* High-Back Carved Leather VIP Armchairs dynamically arranged around the Table */}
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

        {/* Seated DeepSeek AI Opponent Characters — each seat streams in independently as soon as its GLB arrives! */}
        {displayPlayers
          .filter((p) => !p.isHuman && p.status !== 'out')
          .map((ai) => (
            <SceneAssetBoundary key={ai.id}>
              <Suspense fallback={null}>
                <SeatedAiCharacter
                  player={ai}
                  isActing={table ? table.actingSeat === ai.seatIndex : false}
                  isDealer={table ? table.dealerSeat === ai.seatIndex : false}
                  actingSeatSlot={actingSlot}
                  streetKey={streetKey}
                  isWinner={winnerIds.has(ai.id)}
                />
              </Suspense>
            </SceneAssetBoundary>
          ))}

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
