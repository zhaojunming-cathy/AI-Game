import { Html } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing';
import { Suspense, useCallback, useEffect, useMemo, useState } from 'react';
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
 * Fires `onReady` the moment its sibling `<Suspense>` resource finishes resolving.
 */
function SuspenseResolveSignal({ id, onReady }: { id: string; onReady: (id: string) => void }) {
  useEffect(() => {
    onReady(id);
  }, [id, onReady]);
  return null;
}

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

// Camera-FOV priority order: front-center seats (4, 5, 3, 6) load first so visible seats populate immediately,
// followed by mid-wing seats (2, 7) and peripheral seats (1, 8).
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

  // Concurrency-controlled 3D asset streaming queue:
  // Prevents 10 simultaneous GLB fetches from splitting HTTP/2 bandwidth 10 ways on GitHub Pages CDN.
  // Stage 0: Armchairs (0.6MB) + Dealer (0.7MB) finish in ~1-2s.
  // Stage 1+: Up to 2 VIP opponent GLBs stream in concurrently in camera-FOV priority order!
  const [resolvedAssets, setResolvedAssets] = useState<Record<string, boolean>>({});
  const markResolved = useCallback((assetKey: string) => {
    setResolvedAssets((prev) => (prev[assetKey] ? prev : { ...prev, [assetKey]: true }));
  }, []);

  const aiSeats = useMemo(
    () => displayPlayers.filter((p) => !p.isHuman && p.status !== 'out'),
    [displayPlayers]
  );

  const allowedPersonaIds = useMemo(() => {
    const coreStageDone = Boolean(resolvedAssets.__dealer && resolvedAssets.__armchair);
    const prioritized = [...aiSeats].sort(
      (a, b) =>
        (SLOT_CAMERA_PRIORITY[a.totalSeatSlot] ?? 99) -
        (SLOT_CAMERA_PRIORITY[b.totalSeatSlot] ?? 99)
    );

    const allowed = new Set<string>();
    let inFlight = 0;
    const maxConcurrentVips = coreStageDone ? 2 : 0;

    for (const ai of prioritized) {
      const pid = ai.persona?.id ?? ai.id;
      if (resolvedAssets[pid]) {
        allowed.add(pid);
      } else if (inFlight < maxConcurrentVips) {
        allowed.add(pid);
        inFlight++;
      }
    }
    return allowed;
  }, [aiSeats, resolvedAssets]);

  const pendingVipCount = useMemo(() => {
    let pending = resolvedAssets.__dealer ? 0 : 1;
    for (const ai of aiSeats) {
      const pid = ai.persona?.id ?? ai.id;
      if (!resolvedAssets[pid]) pending++;
    }
    return pending;
  }, [aiSeats, resolvedAssets]);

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

        {/* Priority 0: Standing House Croupier (0.71 MB) */}
        <SceneAssetBoundary onSettled={() => markResolved('__dealer')}>
          <Suspense fallback={null}>
            <StandingHouseDealer actingSeatSlot={actingSlot} dealTriggerKey={streetKey} />
            <SuspenseResolveSignal id="__dealer" onReady={markResolved} />
          </Suspense>
        </SceneAssetBoundary>

        {/* Priority 0: High-Back Carved Leather VIP Armchairs (0.60 MB) */}
        <SceneAssetBoundary onSettled={() => markResolved('__armchair')}>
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
            <SuspenseResolveSignal id="__armchair" onReady={markResolved} />
          </Suspense>
        </SceneAssetBoundary>

        {/* Priority 1+: Seated DeepSeek AI Opponents — stream in 2-by-2 in camera-FOV order with instant nameplate placeholders */}
        {aiSeats.map((ai) => {
          const pid = ai.persona?.id ?? ai.id;
          const canStreamNow = allowedPersonaIds.has(pid);
          if (!canStreamNow) {
            return <SeatStreamingPlaceholder key={ai.id} player={ai} />;
          }
          return (
            <SceneAssetBoundary
              key={ai.id}
              fallback={<SeatStreamingPlaceholder player={ai} />}
              onSettled={() => markResolved(pid)}
            >
              <Suspense fallback={<SeatStreamingPlaceholder player={ai} />}>
                <SeatedAiCharacter
                  player={ai}
                  isActing={table ? table.actingSeat === ai.seatIndex : false}
                  isDealer={table ? table.dealerSeat === ai.seatIndex : false}
                  actingSeatSlot={actingSlot}
                  streetKey={streetKey}
                  isWinner={winnerIds.has(ai.id)}
                />
                <SuspenseResolveSignal id={pid} onReady={markResolved} />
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

      <AssetStreamingBadge pendingSeats={pendingVipCount} totalSeats={aiSeats.length + 1} />
    </div>
  );
}
