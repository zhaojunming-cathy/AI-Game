import {
  BrainCircuit,
  ChevronDown,
  Compass,
  Eye,
  Focus,
  Mic,
  MicOff,
  Music,
  PlusCircle,
  RotateCcw,
  Settings,
  Trophy,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { evaluateBestHand } from '../poker/evaluator';
import {
  getContestedSidePotsForHud,
  getLegalActions,
  getPositionLabel,
  getTotalPot,
} from '../poker/engine';
import { Card, Street } from '../poker/types';
import { useGameStore } from '../store/gameStore';

const STREET_TITLES: Record<Street, string> = {
  idle: '待开局',
  preflop: '翻牌前 · PRE-FLOP',
  flop: '翻牌圈 · FLOP',
  turn: '转牌圈 · TURN',
  river: '河牌圈 · RIVER',
  showdown: '摊牌结算 · SHOWDOWN',
};

function CardPill({ card }: { card: Card }) {
  const isRed = card.suit === 'hearts' || card.suit === 'diamonds';
  return (
    <span
      className={`inline-flex items-center justify-center min-w-[32px] px-1.5 py-0.5 rounded-md bg-[#FAF6EC] border border-gold-500/45 font-mono font-bold text-xs shadow ${
        isRed ? 'text-[#B81D28]' : 'text-[#15171C]'
      }`}
    >
      {card.rankLabel}
      {card.suitSymbol}
    </span>
  );
}

const DARK_GOLD_PANEL_STYLE = {
  background: 'linear-gradient(180deg, rgba(14, 16, 23, 0.95) 0%, rgba(9, 11, 16, 0.97) 100%)',
};

const CAMERA_GAZE_PRESETS = [
  ['default', '牌桌'],
  ['left', '左壁炉'],
  ['right', '右吧台'],
  ['chandelier', '穹顶灯'],
] as const;

export function PokerHud() {
  const table = useGameStore((s) => s.table);
  const isSetupModalOpen = useGameStore((s) => s.isSetupModalOpen);
  const openSetupModal = useGameStore((s) => s.openSetupModal);
  const dealNextHand = useGameStore((s) => s.dealNextHand);
  const rebuyHuman = useGameStore((s) => s.rebuyHuman);
  const rebuyBustedAis = useGameStore((s) => s.rebuyBustedAis);
  const submitHumanAction = useGameStore((s) => s.submitHumanAction);

  const isPeekingCards = useGameStore((s) => s.isPeekingCards);
  const setPeekingCards = useGameStore((s) => s.setPeekingCards);
  const [peekLocked, setPeekLocked] = useState(false);
  const [hasSeenCardsThisHand, setHasSeenCardsThisHand] = useState(false);

  const cameraPreset = useGameStore((s) => s.cameraPreset);
  const isFocusedZoom = useGameStore((s) => s.isFocusedZoom);
  const toggleFocusedZoom = useGameStore((s) => s.toggleFocusedZoom);
  const setCameraPreset = useGameStore((s) => s.setCameraPreset);
  const [isGazeMenuOpen, setIsGazeMenuOpen] = useState(false);
  const gazeMenuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!isGazeMenuOpen) return;
    const handlePointerDown = (e: PointerEvent) => {
      if (gazeMenuRef.current && !gazeMenuRef.current.contains(e.target as Node)) {
        setIsGazeMenuOpen(false);
      }
    };
    document.addEventListener('pointerdown', handlePointerDown);
    return () => document.removeEventListener('pointerdown', handlePointerDown);
  }, [isGazeMenuOpen]);

  const isLogDrawerOpen = useGameStore((s) => s.isLogDrawerOpen);
  const toggleLogDrawer = useGameStore((s) => s.toggleLogDrawer);
  const aiThoughtLogs = useGameStore((s) => s.aiThoughtLogs);

  const muted = useGameStore((s) => s.muted);
  const toggleMute = useGameStore((s) => s.toggleMute);
  const bgmEnabled = useGameStore((s) => s.bgmEnabled);
  const toggleBgm = useGameStore((s) => s.toggleBgm);
  const voiceEnabled = useGameStore((s) => s.voiceEnabled);
  const toggleVoice = useGameStore((s) => s.toggleVoice);
  const config = useGameStore((s) => s.config);

  const [raiseInput, setRaiseInput] = useState<number>(0);

  const sessionGeneration = useGameStore((s) => s.sessionGeneration);

  useEffect(() => {
    // When starting a fresh match (hand #1 with empty logs), reset peek lock cleanly
    if (table?.handNumber === 1 && aiThoughtLogs.length === 0) {
      setPeekLocked(false);
    }
  }, [sessionGeneration, table?.handNumber, aiThoughtLogs.length]);

  useEffect(() => {
    setHasSeenCardsThisHand(false);
    if (peekLocked) {
      setPeekingCards(true);
      setHasSeenCardsThisHand(true);
    }
  }, [table?.handNumber, peekLocked, setPeekingCards]);

  useEffect(() => {
    if (isPeekingCards) {
      setHasSeenCardsThisHand(true);
    }
  }, [isPeekingCards]);

  const human = table?.players[0];
  const isHumanTurn = Boolean(table && table.actingSeat === 0 && table.street !== 'showdown');

  const legal = useMemo(() => {
    if (!table || !isHumanTurn) return null;
    return getLegalActions(table, 0);
  }, [table, isHumanTurn]);

  useEffect(() => {
    if (legal && legal.canRaise) {
      setRaiseInput(legal.minRaiseTo);
    }
  }, [legal?.canRaise, legal?.minRaiseTo, table?.street, table?.currentBet]);

  if (!table || !human || isSetupModalOpen) return null;

  const totalPot = getTotalPot(table.players);
  const contestedSidePots = getContestedSidePotsForHud(table.players);

  const fundedSeats = table.players
    .filter((p) => p.status !== 'out' || p.totalCommitted > 0)
    .map((p) => p.seatIndex);
  const humanPosition = getPositionLabel(
    0,
    table.dealerSeat,
    table.sbSeat,
    table.bbSeat,
    fundedSeats
  );

  const humanEval =
    human.holeCards.length === 2
      ? evaluateBestHand([...human.holeCards, ...table.communityCards])
      : null;

  const showHoleCardHudInfo =
    hasSeenCardsThisHand || isPeekingCards || table.street === 'showdown';

  const calcPotFractionRaise = (fraction: number): number => {
    if (!legal || !legal.canRaise) return 0;
    const potAfterCall = totalPot + legal.callAmount;
    const rawTarget = Math.round(table.currentBet + potAfterCall * fraction);
    return Math.max(legal.minRaiseTo, Math.min(legal.maxRaiseTo, rawTarget));
  };

  const bustedAiCount = table.players.filter((p) => !p.isHuman && p.chips <= 0).length;

  return (
    <div className="fixed inset-0 z-30 pointer-events-none flex flex-col justify-between p-3 md:px-5 md:py-3.5">
      {/* === SINGLE-ROW COMPACT TOP BAR (Never wraps over 3D AI Nameplates!) === */}
      <div className="flex items-start justify-between gap-2.5">
        {/* Top-Left: Hand #, Street & Blinds */}
        <div
          style={DARK_GOLD_PANEL_STYLE}
          className="pointer-events-auto shrink-0 px-3.5 py-2 rounded-2xl border border-gold-400/45 shadow-gold flex items-center gap-3"
        >
          <div>
            <div className="text-[10px] tracking-wider text-gold-400 uppercase font-semibold">
              Hand #{table.handNumber} ·{' '}
              {fundedSeats.length === 2 ? 'Heads-Up 单挑' : `${fundedSeats.length} 人桌`}
            </div>
            <div className="text-xs md:text-sm font-serif font-bold text-gold-100">
              {STREET_TITLES[table.street]}
            </div>
          </div>
          <div className="h-6 w-px bg-gold-500/30 hidden sm:block" />
          <div className="text-xs hidden sm:block">
            <div className="text-zinc-400 text-[10px]">盲注 (SB/BB)</div>
            <div className="font-mono font-semibold text-gold-300">
              ${table.smallBlind.toLocaleString()} / ${table.bigBlind.toLocaleString()}
            </div>
          </div>
        </div>

        {/* Top-Center: Total Pot, True All-in Side Pots Breakdown & Community Cards */}
        <div
          style={DARK_GOLD_PANEL_STYLE}
          className="pointer-events-auto px-4 py-2 rounded-2xl border border-gold-400/55 shadow-gold-strong flex flex-col items-center"
        >
          <div className="flex items-center gap-2.5">
            <span className="text-xs text-gold-300 tracking-wider font-serif">
              当前总底池
            </span>
            <span className="text-lg md:text-xl font-mono font-bold bg-gradient-to-r from-gold-100 via-gold-300 to-gold-400 bg-clip-text text-transparent">
              ${totalPot.toLocaleString()}
            </span>
          </div>

          {contestedSidePots.length >= 2 && (
            <div className="flex flex-wrap items-center justify-center gap-1.5 mt-1">
              {contestedSidePots.map((pot) => (
                <span
                  key={pot.id}
                  className="px-2 py-0.5 rounded-full bg-gold-500/20 border border-gold-400/40 text-[10px] font-mono text-gold-100"
                >
                  {pot.label}: ${pot.amount.toLocaleString()} ({pot.eligiblePlayerIds.length}人争)
                </span>
              ))}
            </div>
          )}

          {table.communityCards.length > 0 && (
            <div className="flex items-center gap-1 mt-1">
              {table.communityCards.map((c) => (
                <CardPill key={c.id} card={c} />
              ))}
            </div>
          )}
        </div>

        {/* Top-Right: Compact Non-Wrapping Gaze Pills + Mobile Gaze Menu + Focus + Review + Audio + Settings */}
        <div className="pointer-events-auto flex items-center gap-1.5">
          <div
            style={DARK_GOLD_PANEL_STYLE}
            className="hidden lg:flex items-center gap-0.5 px-2 py-1.5 rounded-xl border border-gold-500/35 text-[11px]"
          >
            <Compass className="w-3.5 h-3.5 text-gold-400 mx-1" />
            {CAMERA_GAZE_PRESETS.map(([preset, label]) => (
              <button
                key={preset}
                onClick={() => {
                  toggleFocusedZoom(false);
                  setCameraPreset(preset);
                }}
                className={`px-2 py-0.5 rounded-lg transition ${
                  cameraPreset === preset && !isFocusedZoom
                    ? 'bg-gold-500/30 text-gold-100 font-semibold'
                    : 'text-zinc-300 hover:bg-gold-500/15 hover:text-gold-200'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {/* Compact Gaze Preset Dropdown for Narrow / Mobile Screens (< 1024px) */}
          <div ref={gazeMenuRef} className="relative lg:hidden">
            <button
              onClick={() => setIsGazeMenuOpen((prev) => !prev)}
              style={isGazeMenuOpen ? undefined : DARK_GOLD_PANEL_STYLE}
              className={`px-2.5 py-2 rounded-xl border text-xs font-medium flex items-center gap-1 transition ${
                isGazeMenuOpen || (cameraPreset !== 'default' && !isFocusedZoom)
                  ? 'bg-gold-500/35 border-gold-300 text-gold-100 shadow-gold'
                  : 'border-gold-500/35 text-zinc-200 hover:border-gold-400'
              }`}
              title="切换环视视角（牌桌 / 左壁炉 / 右吧台 / 穹顶灯）"
            >
              <Compass className="w-3.5 h-3.5 text-gold-300" />
              <span className="hidden sm:inline">
                {CAMERA_GAZE_PRESETS.find(([p]) => p === cameraPreset)?.[1] ?? '视角'}
              </span>
              <ChevronDown
                className={`w-3 h-3 text-gold-300/80 transition-transform ${
                  isGazeMenuOpen ? 'rotate-180' : ''
                }`}
              />
            </button>

            {isGazeMenuOpen && (
              <div
                style={DARK_GOLD_PANEL_STYLE}
                className="absolute right-0 mt-1.5 w-28 py-1 rounded-xl border border-gold-400/50 shadow-gold-strong z-50 flex flex-col"
              >
                {CAMERA_GAZE_PRESETS.map(([preset, label]) => {
                  const active = cameraPreset === preset && !isFocusedZoom;
                  return (
                    <button
                      key={preset}
                      onClick={() => {
                        toggleFocusedZoom(false);
                        setCameraPreset(preset);
                        setIsGazeMenuOpen(false);
                      }}
                      className={`px-3 py-1.5 text-left text-xs transition flex items-center justify-between ${
                        active
                          ? 'bg-gold-500/30 text-gold-100 font-semibold'
                          : 'text-zinc-300 hover:bg-gold-500/15 hover:text-gold-200'
                      }`}
                    >
                      <span>{label}</span>
                      {active && <span className="w-1.5 h-1.5 rounded-full bg-gold-300" />}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          <button
            onClick={() => toggleFocusedZoom()}
            style={isFocusedZoom ? undefined : DARK_GOLD_PANEL_STYLE}
            className={`px-2.5 py-2 rounded-xl border text-xs font-medium flex items-center gap-1 transition ${
              isFocusedZoom
                ? 'bg-gold-500/35 border-gold-300 text-gold-100 shadow-gold'
                : 'border-gold-500/35 text-zinc-200 hover:border-gold-400'
            }`}
            title="快捷键 F：前倾聚焦看清桌面中央公共牌与底池"
          >
            <Focus className="w-3.5 h-3.5 text-gold-300" />
            <span className="hidden md:inline">聚焦(F)</span>
          </button>

          <button
            onClick={() => toggleLogDrawer()}
            style={isLogDrawerOpen ? undefined : DARK_GOLD_PANEL_STYLE}
            className={`px-2.5 py-2 rounded-xl border text-xs font-medium flex items-center gap-1.5 transition ${
              isLogDrawerOpen
                ? 'bg-gold-500/35 border-gold-300 text-gold-100 shadow-gold'
                : 'border-gold-500/35 text-zinc-200 hover:border-gold-400'
            }`}
          >
            <BrainCircuit className="w-3.5 h-3.5 text-gold-300" />
            <span className="hidden md:inline">心理复盘</span>
            {aiThoughtLogs.length > 0 && (
              <span className="px-1.5 py-0.2 rounded-full bg-gold-500/35 text-gold-100 font-mono text-[10px]">
                {aiThoughtLogs.length}
              </span>
            )}
          </button>

          <button
            onClick={toggleVoice}
            style={DARK_GOLD_PANEL_STYLE}
            className={`p-2 rounded-xl border transition ${
              voiceEnabled && !muted
                ? 'border-gold-500/40 text-gold-300'
                : 'border-white/10 text-zinc-500'
            }`}
            title="AI 角色空间人声开关"
          >
            {voiceEnabled && !muted ? <Mic className="w-4 h-4" /> : <MicOff className="w-4 h-4" />}
          </button>

          <button
            onClick={toggleBgm}
            style={DARK_GOLD_PANEL_STYLE}
            className={`p-2 rounded-xl border transition ${
              bgmEnabled && !muted
                ? 'border-gold-500/40 text-gold-300'
                : 'border-white/10 text-zinc-500'
            }`}
            title="背景爵士乐开关"
          >
            <Music className="w-4 h-4" />
          </button>

          <button
            onClick={toggleMute}
            style={DARK_GOLD_PANEL_STYLE}
            className="p-2 rounded-xl border border-gold-500/40 text-gold-300 hover:border-gold-400 transition"
            title={muted ? '取消静音' : '全部静音'}
          >
            {muted ? <VolumeX className="w-4 h-4 text-rose-400" /> : <Volume2 className="w-4 h-4" />}
          </button>

          <button
            onClick={openSetupModal}
            style={DARK_GOLD_PANEL_STYLE}
            className="p-2 rounded-xl border border-gold-500/40 text-gold-300 hover:border-gold-400 transition"
            title="牌局配置 & DeepSeek API 设置"
          >
            <Settings className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* === CENTER SHOWDOWN / SETTLEMENT FLOATING CARD (Shifts smoothly left when Review Drawer is open so zero overlap!) === */}
      {table.street === 'showdown' && table.showdown && (
        <div
          style={{
            background:
              'linear-gradient(180deg, rgba(14, 16, 23, 0.97) 0%, rgba(8, 10, 15, 0.98) 100%)',
          }}
          className={`pointer-events-auto my-auto max-w-lg w-full rounded-2xl border border-gold-400/65 shadow-gold-strong p-5 text-gold-100 transition-all duration-300 ${
            isLogDrawerOpen ? 'self-start ml-2 lg:ml-10' : 'self-center'
          }`}
        >
          <div className="flex items-center gap-2 text-gold-300 text-xs font-semibold uppercase tracking-widest mb-1">
            <Trophy className="w-4 h-4 text-gold-400" />
            第 #{table.handNumber} 手结算 · WSOP 官方摊牌判定
          </div>
          <h2 className="text-lg md:text-xl font-serif font-bold text-gold-100">
            {table.showdown.headlineZh}
          </h2>

          {/* Pot & Side Pot Awards */}
          <div className="mt-3 space-y-1.5">
            {table.showdown.awards.map((aw, idx) => (
              <div
                key={idx}
                className="flex flex-wrap items-center justify-between px-3 py-2 rounded-lg bg-[#161924] border border-gold-500/35 text-xs"
              >
                <span className="font-semibold text-gold-300">
                  {aw.potLabel} (${aw.amount.toLocaleString()})
                </span>
                <div className="flex flex-wrap gap-2">
                  {aw.winners.map((w) => (
                    <span key={w.playerId} className="font-mono font-semibold text-gold-100">
                      {w.playerName} +${w.share.toLocaleString()}
                      {w.oddChipBonus ? ' (含奇数余筹)' : ''}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>

          {/* Revealed Contender Hands in Exact WSOP Showdown Order */}
          {!table.showdown.uncontested && (
            <div className="mt-3 pt-3 border-t border-white/15 space-y-1.5 max-h-44 overflow-y-auto">
              <div className="text-[11px] text-zinc-300">
                亮牌顺序（国际标准：河牌最后主动进攻方或庄家左侧顺时针依次亮牌）：
              </div>
              {table.showdown.revealOrderPlayerIds.map((pid, orderIdx) => {
                const p = table.players.find((pl) => pl.id === pid);
                const ev = table.showdown?.evaluatedHands[pid];
                if (!p) return null;
                const isRevealedYet = table.showdown?.revealedPlayerIds.includes(pid);
                return (
                  <div
                    key={pid}
                    className="flex items-center justify-between px-3 py-1.5 rounded-lg bg-black/60 border border-white/10 text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] font-mono text-gold-400">
                        #{orderIdx + 1}
                      </span>
                      <span className="font-medium text-zinc-100">{p.name}</span>
                    </div>
                    {isRevealedYet ? (
                      <div className="flex items-center gap-2">
                        <span className="text-gold-300 font-semibold text-[11px]">
                          {ev?.summaryZh}
                        </span>
                        <div className="flex gap-1">
                          {p.holeCards.map((c) => (
                            <CardPill key={c.id} card={c} />
                          ))}
                        </div>
                      </div>
                    ) : (
                      <span className="text-zinc-400 text-[11px] animate-pulse">
                        正在亮牌...
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {/* Next Hand / Rebuy / AI Thought Review Actions */}
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2.5">
            <button
              onClick={() => toggleLogDrawer(!isLogDrawerOpen)}
              className="px-3.5 py-2 rounded-xl bg-[#191D2B] hover:bg-[#22273A] border border-gold-400/50 text-xs font-medium text-gold-200 flex items-center gap-1.5 transition"
            >
              <BrainCircuit className="w-4 h-4 text-gold-400" />
              {isLogDrawerOpen ? '收起心理复盘' : '查看本局 DeepSeek 心理复盘'}
            </button>

            <div className="flex items-center gap-2">
              {bustedAiCount > 0 && human.chips > 0 && (
                <button
                  onClick={rebuyBustedAis}
                  className="px-3 py-2 rounded-xl bg-[#191D2B] hover:bg-[#22273A] border border-white/20 text-xs text-zinc-100 transition"
                >
                  为淘汰 AI 补码 ({bustedAiCount})
                </button>
              )}

              {human.chips <= 0 ? (
                <>
                  <button
                    onClick={() => rebuyHuman(config.buyIn)}
                    className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-emerald-500 hover:from-emerald-500 hover:to-emerald-400 text-white font-bold text-xs flex items-center gap-1.5 shadow-lg transition"
                  >
                    <PlusCircle className="w-4 h-4" />
                    补充本金 +${config.buyIn.toLocaleString()}
                  </button>
                  <button
                    onClick={openSetupModal}
                    className="px-3.5 py-2.5 rounded-xl bg-[#191D2B] hover:bg-[#22273A] border border-gold-400/55 text-gold-200 font-semibold text-xs flex items-center gap-1.5 transition"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    重开新局
                  </button>
                </>
              ) : (
                <button
                  onClick={dealNextHand}
                  className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-gold-600 via-gold-400 to-gold-500 hover:from-gold-500 hover:to-gold-300 text-obsidian-950 font-bold text-xs md:text-sm tracking-wide shadow-gold-strong transition"
                >
                  继续发下一手牌 →
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* === BOTTOM BAR: Human VIP Master Seat Status, Peek Controls & Action Console === */}
      <div className="flex flex-col lg:flex-row items-stretch lg:items-end justify-between gap-3">
        {/* Bottom-Left: Human Bankroll, Position, Card Peek Button & Real-Time Hand Evaluator */}
        <div
          style={DARK_GOLD_PANEL_STYLE}
          className="pointer-events-auto px-4 py-2.5 rounded-2xl border border-gold-400/45 shadow-gold flex flex-wrap items-center gap-3.5"
        >
          <div>
            <div className="flex items-center gap-2">
              <span className="px-2 py-0.5 rounded bg-gold-500/25 border border-gold-400/50 text-gold-200 font-mono font-bold text-[11px]">
                {humanPosition}
              </span>
              <span className="text-xs font-semibold text-gold-100">您 (VIP 主席位)</span>
              {human.status === 'folded' && (
                <span className="text-[11px] text-zinc-400">(已弃牌)</span>
              )}
              {human.status === 'all_in' && (
                <span className="text-[11px] text-rose-400 font-bold">(ALL-IN 全下)</span>
              )}
            </div>
            <div className="mt-0.5 flex items-baseline gap-3">
              <span className="text-lg font-mono font-bold text-gold-300">
                ${human.chips.toLocaleString()}
              </span>
              {human.betThisStreet > 0 && (
                <span className="text-xs font-mono text-emerald-300">
                  当轮下注: ${human.betThisStreet.toLocaleString()}
                </span>
              )}
            </div>
          </div>

          <div className="h-8 w-px bg-gold-500/30 hidden sm:block" />

          {/* Interactive 3D Peek Trigger & Hand Strength Indicator */}
          <div className="flex items-center gap-2.5">
            <div className="flex items-center gap-1.5">
              <button
                onPointerDown={() => setPeekingCards(true)}
                onPointerUp={() => {
                  if (!peekLocked) setPeekingCards(false);
                }}
                onPointerLeave={() => {
                  if (!peekLocked) setPeekingCards(false);
                }}
                className={`px-3 py-1.5 rounded-xl border text-xs font-semibold flex items-center gap-1.5 transition select-none ${
                  isPeekingCards
                    ? 'bg-gold-400 text-obsidian-950 border-gold-200 shadow-gold'
                    : 'bg-gold-500/20 hover:bg-gold-500/30 text-gold-200 border-gold-400/50'
                }`}
              >
                <Eye className="w-3.5 h-3.5" />
                掀起牌角 (Space)
              </button>
              <button
                onClick={() => {
                  const next = !peekLocked;
                  setPeekLocked(next);
                  setPeekingCards(next);
                }}
                className={`px-2.5 py-1.5 rounded-xl border text-[11px] font-medium transition ${
                  peekLocked
                    ? 'bg-amber-500/30 border-amber-400 text-amber-100'
                    : 'bg-black/55 border-white/15 text-zinc-300 hover:text-gold-200'
                }`}
                title="保持底牌掀起状态"
              >
                {peekLocked ? '已锁定看牌' : '锁定'}
              </button>
            </div>

            {showHoleCardHudInfo && human.holeCards.length === 2 ? (
              <div className="flex items-center gap-2 pl-1">
                <div className="flex gap-1">
                  {human.holeCards.map((c) => (
                    <CardPill key={c.id} card={c} />
                  ))}
                </div>
                {humanEval && (
                  <div className="px-2.5 py-1 rounded-lg bg-emerald-950/90 border border-emerald-400/50">
                    <div className="text-[10px] text-emerald-300">实时成牌提示</div>
                    <div className="text-xs font-bold text-emerald-100">
                      {humanEval.summaryZh}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <span className="text-[11px] text-zinc-300 max-w-[150px] leading-tight">
                移至桌面底牌或按 Space 掀起牌角偷看
              </span>
            )}
          </div>
        </div>

        {/* Bottom-Right: Active Human Betting & Raise Sizing Console */}
        {isHumanTurn && legal ? (
          <div
            style={DARK_GOLD_PANEL_STYLE}
            className="pointer-events-auto px-4 py-3 rounded-2xl border border-gold-400/65 shadow-gold-strong flex flex-col gap-2.5 w-full lg:w-[520px] max-w-full"
          >
            {legal.canRaise ? (
              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-1.5">
                  <span className="text-[11px] text-gold-300 font-medium">
                    快捷加注尺度 (Raise To):
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {[
                      { label: '最小加注', val: legal.minRaiseTo },
                      { label: '1/2 底池', val: calcPotFractionRaise(0.5) },
                      { label: '3/4 底池', val: calcPotFractionRaise(0.75) },
                      { label: '满池 Pot', val: calcPotFractionRaise(1.0) },
                      { label: '全下 All-in', val: legal.maxRaiseTo },
                    ].map((preset) => (
                      <button
                        key={preset.label}
                        onClick={() => setRaiseInput(preset.val)}
                        className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border transition ${
                          raiseInput === preset.val
                            ? 'bg-gold-500/35 border-gold-300 text-gold-100'
                            : 'bg-black/55 border-white/15 text-zinc-200 hover:border-gold-500/45'
                        }`}
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <input
                    type="range"
                    min={legal.minRaiseTo}
                    max={legal.maxRaiseTo}
                    step={Math.max(1, table.smallBlind)}
                    value={Math.min(
                      legal.maxRaiseTo,
                      Math.max(legal.minRaiseTo, raiseInput)
                    )}
                    onChange={(e) => setRaiseInput(Number(e.target.value))}
                    className="flex-1 gold-slider"
                  />
                  <div className="relative w-32">
                    <span className="absolute left-2.5 top-1/2 -translate-y-1/2 text-gold-400 font-mono text-xs">
                      $
                    </span>
                    <input
                      type="number"
                      min={legal.minRaiseTo}
                      max={legal.maxRaiseTo}
                      value={raiseInput}
                      onChange={(e) => setRaiseInput(Number(e.target.value))}
                      className="w-full pl-6 pr-2 py-1 rounded-lg bg-black/70 border border-gold-400/50 text-gold-100 font-mono text-xs font-bold focus:outline-none focus:border-gold-300"
                    />
                  </div>
                </div>
              </div>
            ) : (
              !legal.canCheck && (
                <div className="text-[11px] text-amber-200 px-2.5 py-1.5 rounded-lg bg-amber-950/75 border border-amber-400/35">
                  {legal.canAllIn && legal.allInTo > table.currentBet
                    ? `剩余筹码不足完整最小加注额 ($${(table.currentBet + legal.minRaiseIncrement).toLocaleString()})，可选择全下 $${legal.allInTo.toLocaleString()}`
                    : '根据 WSOP/TDA 规则：不足额全下未重开加注权（或有效筹码已封顶），当前仅可跟注或弃牌'}
                </div>
              )
            )}

            <div className="grid grid-cols-3 gap-2.5">
              <button
                onClick={() => submitHumanAction('fold')}
                className="py-2.5 px-4 rounded-xl bg-zinc-900 hover:bg-rose-950 border border-white/20 hover:border-rose-400/60 text-zinc-100 hover:text-rose-100 font-semibold text-xs md:text-sm transition"
              >
                弃牌 (Fold)
              </button>

              {legal.canCheck ? (
                <button
                  onClick={() => submitHumanAction('check')}
                  className="py-2.5 px-4 rounded-xl bg-emerald-950 hover:bg-emerald-900 border border-emerald-400/60 text-emerald-100 font-bold text-xs md:text-sm transition shadow"
                >
                  过牌 (Check)
                </button>
              ) : (
                <button
                  onClick={() => submitHumanAction('call')}
                  className="py-2.5 px-4 rounded-xl bg-emerald-950 hover:bg-emerald-900 border border-emerald-400/60 text-emerald-100 font-bold text-xs md:text-sm transition shadow"
                >
                  {human.chips <= legal.callAmount
                    ? `全下跟注 $${legal.callAmount.toLocaleString()}`
                    : `跟注 (Call $${legal.callAmount.toLocaleString()})`}
                </button>
              )}

              {legal.canRaise ? (
                <button
                  onClick={() => {
                    const clamped = Math.max(
                      legal.minRaiseTo,
                      Math.min(legal.maxRaiseTo, raiseInput)
                    );
                    if (clamped >= legal.maxRaiseTo) {
                      submitHumanAction('all_in');
                    } else {
                      submitHumanAction('raise', clamped);
                    }
                  }}
                  className="py-2.5 px-4 rounded-xl bg-gradient-to-r from-gold-600 via-gold-400 to-gold-500 hover:from-gold-500 hover:to-gold-300 text-obsidian-950 font-bold text-xs md:text-sm shadow-gold transition"
                >
                  {raiseInput >= legal.maxRaiseTo
                    ? `全下 All-in $${legal.maxRaiseTo.toLocaleString()}`
                    : table.currentBet === 0
                      ? `下注 $${Math.max(legal.minRaiseTo, raiseInput).toLocaleString()}`
                      : `加注至 $${Math.max(legal.minRaiseTo, raiseInput).toLocaleString()}`}
                </button>
              ) : legal.canAllIn && legal.allInTo > table.currentBet ? (
                <button
                  onClick={() => submitHumanAction('all_in')}
                  className="py-2.5 px-4 rounded-xl bg-gradient-to-r from-rose-600 to-amber-500 text-white font-bold text-xs md:text-sm shadow-lg transition"
                >
                  全下 All-in (${legal.allInTo.toLocaleString()})
                </button>
              ) : (
                <button
                  disabled
                  className="py-2.5 px-4 rounded-xl bg-black/50 border border-white/10 text-zinc-500 font-semibold text-xs cursor-not-allowed"
                >
                  加注已锁定
                </button>
              )}
            </div>
          </div>
        ) : (
          table.street !== 'showdown' && (
            <div
              style={DARK_GOLD_PANEL_STYLE}
              className="pointer-events-auto px-5 py-3 rounded-2xl border border-gold-500/40 text-xs text-gold-200 flex items-center gap-2.5 self-end"
            >
              <span className="w-2 h-2 rounded-full bg-gold-400 animate-ping" />
              {table.isAllInRunout
                ? '全下摊牌亮牌完毕 · 荷官正在依次发出公共牌...'
                : table.actingSeat !== null
                  ? `等待 ${table.players[table.actingSeat]?.name ?? '对手'} (DeepSeek) 思考行动...`
                  : '荷官正在聚拢筹码并发牌...'}
            </div>
          )
        )}
      </div>
    </div>
  );
}
