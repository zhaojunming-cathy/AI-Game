import { create } from 'zustand';
import {
  DEFAULT_DEEPSEEK_API_KEY,
  DEFAULT_DEEPSEEK_BASE_URL,
  DEFAULT_DEEPSEEK_MODEL,
  requestAiPokerDecision,
  testDeepSeekConnection,
} from '../ai/deepseekClient';
import { soundEngine, SpatialAnchor } from '../audio/soundEngine';
import { voiceEngine } from '../audio/voiceEngine';
import {
  advanceStreetOrShowdown,
  applyPlayerAction,
  createInitialPlayers,
  getTotalPot,
  startNewHand,
  TableEngineState,
} from '../poker/engine';
import { AiThoughtLog, GameConfig, PlayerActionType } from '../poker/types';

export type CameraFocusPreset = 'default' | 'board' | 'peek' | 'left' | 'right' | 'chandelier';

interface GameStoreState {
  // Setup & configuration
  isSetupModalOpen: boolean;
  config: GameConfig;
  apiStatus: {
    checking: boolean;
    ok: boolean | null;
    message: string;
    latencyMs?: number;
  };

  // Core poker table state
  table: TableEngineState | null;
  aiThoughtLogs: AiThoughtLog[];
  sessionGeneration: number; // incremented on new game/hand to cancel stale async AI timers

  // FPV & Interactive UI state
  isPeekingCards: boolean;
  cameraPreset: CameraFocusPreset;
  isFocusedZoom: boolean; // Right-click or 'F' lean-forward zoom onto board & pot
  isLogDrawerOpen: boolean;
  muted: boolean;
  bgmEnabled: boolean;
  voiceEnabled: boolean;

  // Actions
  updateConfig: (patch: Partial<GameConfig>) => void;
  verifyApi: () => Promise<void>;
  openSetupModal: () => void;
  closeSetupModal: () => void;
  startMatch: (overrideConfig?: Partial<GameConfig>) => void;
  dealNextHand: () => void;
  rebuyHuman: (amount?: number) => void;
  rebuyBustedAis: () => void;
  submitHumanAction: (action: PlayerActionType, targetStreetBet?: number) => void;

  // FPV & Audio controls
  setPeekingCards: (peeking: boolean) => void;
  setCameraPreset: (preset: CameraFocusPreset) => void;
  toggleFocusedZoom: (force?: boolean) => void;
  toggleLogDrawer: (force?: boolean) => void;
  toggleMute: () => void;
  toggleBgm: () => void;
  toggleVoice: () => void;
}

const delay = (ms: number) => new Promise((res) => setTimeout(res, ms));
const SAVED_API_KEY_STORAGE_KEY = 'mc_royal_holdem_deepseek_key';

function loadInitialApiKey(): string {
  if (typeof window !== 'undefined') {
    try {
      const saved = window.localStorage.getItem(SAVED_API_KEY_STORAGE_KEY);
      if (saved && saved.trim().length > 0) {
        return saved.trim();
      }
    } catch {
      // Ignore storage restrictions
    }
  }
  return DEFAULT_DEEPSEEK_API_KEY;
}

export const useGameStore = create<GameStoreState>((set, get) => {
  function playSpatialActionSound(
    action: PlayerActionType,
    anchor: SpatialAnchor,
    isAiGestureDriven = false
  ) {
    if (action === 'fold') {
      soundEngine.playCardSlide(anchor);
    } else if (action === 'check') {
      // For AI players, `Characters.tsx` fires the 2 frame-exact knuckle taps directly on leather-rail contact!
      if (!isAiGestureDriven) {
        soundEngine.playCheckTap(anchor);
      }
    } else if (action === 'all_in') {
      soundEngine.playAllIn(anchor);
    } else if (action === 'raise') {
      soundEngine.playChipClink(5, anchor);
    } else {
      soundEngine.playChipClink(3, anchor);
    }
  }

  /**
   * Internal autonomous turn orchestrator:
   * Drives AI DeepSeek queries, synchronized 3D arm anticipation -> chip release -> spatial foley + voice lip-sync,
   * street transitions, dramatic All-in runout card flips, and progressive WSOP showdown reveals.
   */
  const driveGameLoop = async (gen: number) => {
    while (get().sessionGeneration === gen) {
      const currentTable = get().table;
      if (!currentTable) return;

      // 1. Showdown finished -> progressive card reveal animation with seat-spatial card flip audio
      if (currentTable.street === 'showdown') {
        const sd = currentTable.showdown;
        if (
          sd &&
          !sd.uncontested &&
          sd.revealedPlayerIds.length < sd.revealOrderPlayerIds.length
        ) {
          for (const pid of sd.revealOrderPlayerIds) {
            if (get().sessionGeneration !== gen) return;
            const latest = get().table;
            if (!latest || !latest.showdown) return;
            if (!latest.showdown.revealedPlayerIds.includes(pid)) {
              const revPlayer = latest.players.find((pl) => pl.id === pid);
              soundEngine.playCardFlip(revPlayer?.totalSeatSlot ?? 'board');
              set({
                table: {
                  ...latest,
                  showdown: {
                    ...latest.showdown,
                    revealedPlayerIds: [...latest.showdown.revealedPlayerIds, pid],
                  },
                },
              });
              await delay(540);
            }
          }
        }
        const firstWinnerId = sd?.awards[0]?.winners[0]?.playerId;
        const winSeat =
          currentTable.players.find((pl) => pl.id === firstWinnerId)?.totalSeatSlot ?? 'board';
        soundEngine.playWinPot(winSeat);
        return;
      }

      // 2. If actingSeat is null (street betting round completed or all-in runout) -> deal next street!
      if (currentTable.actingSeat === null) {
        const pauseMs = currentTable.isAllInRunout ? 1350 : 760;
        await delay(pauseMs);
        if (get().sessionGeneration !== gen) return;

        const latest = get().table;
        if (!latest || latest.street === 'showdown') continue;

        const nextTable = advanceStreetOrShowdown(latest);
        if (nextTable.street !== 'showdown') {
          if (nextTable.street === 'flop') {
            soundEngine.playDealBurst(3);
            setTimeout(() => soundEngine.playCardFlip('board'), 220);
          } else {
            soundEngine.playCardSlide('dealer');
            setTimeout(() => soundEngine.playCardFlip('board'), 110);
          }
        }
        set({ table: nextTable });
        continue;
      }

      // 3. Someone's turn to act!
      const actingPlayer = currentTable.players[currentTable.actingSeat];
      if (!actingPlayer) return;

      // If it's the Human player's turn, stop loop and wait for `submitHumanAction`
      if (actingPlayer.isHuman) {
        return;
      }

      // 4. AI Opponent's turn -> Mark `isThinking: true` and query DeepSeek!
      const seatIdx = actingPlayer.seatIndex;
      set({
        table: {
          ...currentTable,
          players: currentTable.players.map((p, idx) =>
            idx === seatIdx ? { ...p, isThinking: true, pendingGesture: undefined } : p
          ),
        },
      });

      const minThinkDelay = delay(900);
      const [decision] = await Promise.all([
        requestAiPokerDecision(currentTable, seatIdx, {
          apiKey: get().config.apiKey,
          apiBaseUrl: get().config.apiBaseUrl,
          model: get().config.model,
        }),
        minThinkDelay,
      ]);

      if (get().sessionGeneration !== gen) return;
      const postWaitTable = get().table;
      if (!postWaitTable || postWaitTable.actingSeat !== seatIdx) return;

      // PHASE A (Anticipation + 3D Voice):
      // Start 3D arm reach (`pendingGesture`), show speech bubble & play 3D spatial persona voice with live 15-viseme lip-sync!
      const nowTs = Date.now();
      const totalPot = getTotalPot(postWaitTable.players);
      const isNotablePot = totalPot >= postWaitTable.bigBlind * 8;

      voiceEngine.speakCharacterTurn(
        actingPlayer,
        decision.action,
        decision.tableTalk,
        isNotablePot
      );

      set({
        table: {
          ...postWaitTable,
          players: postWaitTable.players.map((p, idx) =>
            idx === seatIdx
              ? {
                  ...p,
                  isThinking: false,
                  pendingGesture: decision.action,
                  pendingGestureAt: nowTs,
                  tableTalk: decision.tableTalk ?? p.tableTalk,
                  tableTalkAt: decision.tableTalk ? nowTs : p.tableTalkAt,
                }
              : p
          ),
        },
      });

      // Wait exact physical arm-reach / chip-pickup anticipation window so chips & sound launch right from the character's hand!
      const contactDelayMs =
        decision.action === 'check'
          ? 330
          : decision.action === 'fold'
            ? 350
            : decision.action === 'all_in'
              ? 470
              : 420;
      await delay(contactDelayMs);

      if (get().sessionGeneration !== gen) return;
      const preCommitTable = get().table;
      if (!preCommitTable || preCommitTable.actingSeat !== seatIdx) return;

      // PHASE B (Contact / Release Apex):
      // Trigger spatial ceramic chip / card slide foley & launch 3D chips/muck simultaneously!
      playSpatialActionSound(decision.action, actingPlayer.totalSeatSlot, true);

      const thoughtEntry: AiThoughtLog = {
        id: `${preCommitTable.handNumber}_${preCommitTable.street}_${actingPlayer.id}_${Date.now()}`,
        handNumber: preCommitTable.handNumber,
        street: preCommitTable.street,
        playerId: actingPlayer.id,
        playerName: actingPlayer.name,
        personaTag: actingPlayer.persona?.tag ?? 'AI',
        holeCards: [...actingPlayer.holeCards],
        communityCards: [...preCommitTable.communityCards],
        action: decision.action,
        amount: decision.targetStreetBet,
        thought: decision.thought,
        tableTalk: decision.tableTalk,
        source: decision.source,
        latencyMs: decision.latencyMs,
      };

      const updatedTable = applyPlayerAction(
        preCommitTable,
        seatIdx,
        decision.action,
        decision.targetStreetBet,
        decision.tableTalk
      );
      // Clear pendingGesture cleanly after commit (gesture smoothly completes follow-through via `lastAction`!)
      updatedTable.players = updatedTable.players.map((p, idx) =>
        idx === seatIdx ? { ...p, pendingGesture: undefined } : p
      );

      set((s) => ({
        table: updatedTable,
        aiThoughtLogs: [...s.aiThoughtLogs, thoughtEntry],
      }));

      // PHASE C (Follow-through Settle before next seat acts)
      await delay(460);
    }
  };

  return {
    isSetupModalOpen: true,
    config: {
      aiCount: 5,
      buyIn: 10000,
      smallBlind: 50,
      bigBlind: 100,
      apiKey: loadInitialApiKey(),
      apiBaseUrl: DEFAULT_DEEPSEEK_BASE_URL,
      model: DEFAULT_DEEPSEEK_MODEL,
    },
    apiStatus: {
      checking: false,
      ok: null,
      message: loadInitialApiKey()
        ? '准备就绪，内置 DeepSeek 官方直连配置'
        : '准备就绪（输入 DeepSeek API Key 可开启大模型实时博弈，未填自动启用高智商本地策略）',
    },

    table: null,
    aiThoughtLogs: [],
    sessionGeneration: 0,

    isPeekingCards: false,
    cameraPreset: 'default',
    isFocusedZoom: false,
    isLogDrawerOpen: false,
    muted: false,
    bgmEnabled: true,
    voiceEnabled: true,

    updateConfig: (patch) => {
      if (typeof patch.apiKey === 'string' && typeof window !== 'undefined') {
        try {
          if (patch.apiKey.trim()) {
            window.localStorage.setItem(SAVED_API_KEY_STORAGE_KEY, patch.apiKey.trim());
          } else {
            window.localStorage.removeItem(SAVED_API_KEY_STORAGE_KEY);
          }
        } catch {
          // Ignore storage restrictions
        }
      }
      set((s) => ({
        config: { ...s.config, ...patch },
      }));
    },

    verifyApi: async () => {
      const { apiBaseUrl, apiKey, model } = get().config;
      if (!apiKey || apiKey.trim().length === 0) {
        set({
          apiStatus: {
            checking: false,
            ok: null,
            message: '未填写 API Key（可直接落座体验内置高智商角色策略，或填入 DeepSeek Key 开启大模型实时博弈）',
          },
        });
        return;
      }
      set({
        apiStatus: {
          checking: true,
          ok: null,
          message: '正在测试 DeepSeek 实时接口连通性...',
        },
      });
      const res = await testDeepSeekConnection(apiBaseUrl, apiKey, model);
      set({
        apiStatus: {
          checking: false,
          ok: res.ok,
          message: res.message,
          latencyMs: res.latencyMs,
        },
      });
    },

    openSetupModal: () => set({ isSetupModalOpen: true }),
    closeSetupModal: () => {
      if (get().table) {
        set({ isSetupModalOpen: false });
      }
    },

    startMatch: (overrideConfig) => {
      soundEngine.unlock();
      voiceEngine.stopAll();
      const mergedConfig = { ...get().config, ...overrideConfig };
      const sb = Math.max(1, Math.floor(mergedConfig.smallBlind));
      const bb = Math.max(sb * 2, Math.floor(mergedConfig.bigBlind));
      const buyIn = Math.max(bb * 10, Math.floor(mergedConfig.buyIn));
      const finalConfig: GameConfig = {
        ...mergedConfig,
        smallBlind: sb,
        bigBlind: bb,
        buyIn,
      };

      const initialPlayers = createInitialPlayers(finalConfig);
      const firstTable = startNewHand(initialPlayers, -1, 1, sb, bb);
      const nextGen = get().sessionGeneration + 1;

      soundEngine.playShuffle();
      setTimeout(() => soundEngine.playDealBurst(Math.min(6, initialPlayers.length)), 260);

      set({
        config: finalConfig,
        table: firstTable,
        aiThoughtLogs: [],
        isSetupModalOpen: false,
        isPeekingCards: false,
        isLogDrawerOpen: false,
        isFocusedZoom: false,
        cameraPreset: 'default',
        sessionGeneration: nextGen,
      });

      driveGameLoop(nextGen);
    },

    dealNextHand: () => {
      soundEngine.unlock();
      voiceEngine.stopAll();
      const { table, config, sessionGeneration } = get();
      if (!table) return;

      let players = table.players.map((p) => ({ ...p, pendingGesture: undefined }));
      const human = players[0];
      if (human.chips <= 0) {
        return;
      }

      const fundedCount = players.filter((p) => p.chips > 0).length;
      if (fundedCount < 2) {
        players = players.map((p) =>
          !p.isHuman && p.chips <= 0 ? { ...p, chips: config.buyIn, status: 'active' } : p
        );
      }

      const nextHandNum = table.handNumber + 1;
      const nextTable = startNewHand(
        players,
        table.dealerSeat,
        nextHandNum,
        config.smallBlind,
        config.bigBlind
      );
      const nextGen = sessionGeneration + 1;

      soundEngine.playShuffle();
      setTimeout(() => soundEngine.playDealBurst(Math.min(6, players.length)), 260);

      set({
        table: nextTable,
        isPeekingCards: false,
        sessionGeneration: nextGen,
      });

      driveGameLoop(nextGen);
    },

    rebuyHuman: (amount) => {
      const { table, config } = get();
      if (!table) return;
      const addChips = amount ?? config.buyIn;
      const updatedPlayers = table.players.map((p) =>
        p.isHuman ? { ...p, chips: p.chips + addChips, status: 'active' as const } : p
      );
      soundEngine.playChipClink(5, 0);
      set({
        table: {
          ...table,
          players: updatedPlayers,
        },
      });
    },

    rebuyBustedAis: () => {
      const { table, config } = get();
      if (!table) return;
      const updatedPlayers = table.players.map((p) =>
        !p.isHuman && p.chips <= 0
          ? { ...p, chips: config.buyIn, status: 'active' as const }
          : p
      );
      soundEngine.playChipClink(4, 'board');
      set({
        table: {
          ...table,
          players: updatedPlayers,
        },
      });
    },

    submitHumanAction: (action, targetStreetBet) => {
      soundEngine.unlock();
      const { table, sessionGeneration } = get();
      if (!table || table.actingSeat !== 0) return;

      playSpatialActionSound(action, 0, false);

      const nextTable = applyPlayerAction(table, 0, action, targetStreetBet);
      const nextGen = sessionGeneration + 1;

      set({
        table: nextTable,
        sessionGeneration: nextGen,
      });

      driveGameLoop(nextGen);
    },

    setPeekingCards: (peeking) => {
      if (peeking !== get().isPeekingCards) {
        if (peeking) soundEngine.playCardPeek();
        set({ isPeekingCards: peeking });
      }
    },

    setCameraPreset: (preset) => set({ cameraPreset: preset }),

    toggleFocusedZoom: (force) =>
      set((s) => ({
        isFocusedZoom: force !== undefined ? force : !s.isFocusedZoom,
      })),

    toggleLogDrawer: (force) =>
      set((s) => ({
        isLogDrawerOpen: force !== undefined ? force : !s.isLogDrawerOpen,
      })),

    toggleMute: () =>
      set((s) => {
        const next = !s.muted;
        soundEngine.setMuted(next);
        if (next) voiceEngine.stopAll();
        return { muted: next };
      }),

    toggleBgm: () =>
      set((s) => {
        const next = !s.bgmEnabled;
        soundEngine.setBgmEnabled(next);
        return { bgmEnabled: next };
      }),

    toggleVoice: () =>
      set((s) => {
        const next = !s.voiceEnabled;
        voiceEngine.setVoiceEnabled(next);
        return { voiceEnabled: next };
      }),
  };
});
