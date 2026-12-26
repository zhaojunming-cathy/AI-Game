import {
  CheckCircle2,
  Coins,
  Cpu,
  Crown,
  Eye,
  EyeOff,
  Loader2,
  Play,
  RefreshCw,
  Sparkles,
  Users,
  WifiOff,
  X,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { AI_PERSONAS } from '../poker/personas';
import { useGameStore } from '../store/gameStore';

const BUY_IN_PRESETS = [
  { buyIn: 1000, sb: 5, bb: 10, label: '$1,000', desc: '100 BB ($5/$10)' },
  { buyIn: 5000, sb: 25, bb: 50, label: '$5,000', desc: '100 BB ($25/$50)' },
  { buyIn: 10000, sb: 50, bb: 100, label: '$10,000', desc: '100 BB ($50/$100)' },
  { buyIn: 50000, sb: 250, bb: 500, label: '$50,000', desc: '100 BB ($250/$500)' },
];

export function SetupModal() {
  const isOpen = useGameStore((s) => s.isSetupModalOpen);
  const table = useGameStore((s) => s.table);
  const config = useGameStore((s) => s.config);
  const apiStatus = useGameStore((s) => s.apiStatus);
  const updateConfig = useGameStore((s) => s.updateConfig);
  const verifyApi = useGameStore((s) => s.verifyApi);
  const startMatch = useGameStore((s) => s.startMatch);
  const closeSetupModal = useGameStore((s) => s.closeSetupModal);

  const [showApiKey, setShowApiKey] = useState(false);

  // Auto-verify DeepSeek API once when opening Setup Modal ONLY if an API key is actually configured
  useEffect(() => {
    if (isOpen && apiStatus.ok === null && !apiStatus.checking && config.apiKey.trim().length > 0) {
      verifyApi();
    }
  }, [isOpen, apiStatus.ok, apiStatus.checking, config.apiKey, verifyApi]);

  if (!isOpen) return null;

  const selectedPersonas = AI_PERSONAS.slice(0, config.aiCount);
  const bbDepth = config.bigBlind > 0 ? Math.round(config.buyIn / config.bigBlind) : 100;

  const tableTypeLabel =
    config.aiCount === 1
      ? 'Heads-Up 国际单挑桌 (2人)'
      : config.aiCount === 5
        ? '6-Max 国际标准桌 (6人)'
        : config.aiCount === 8
          ? 'Full Ring 皇家满员桌 (9人)'
          : `${config.aiCount + 1} 人定制私享桌`;

  const handleSelectBuyInPreset = (buyIn: number, sb: number, bb: number) => {
    updateConfig({ buyIn, smallBlind: sb, bigBlind: bb });
  };

  const handleCustomBuyInChange = (val: number) => {
    const cleanBuyIn = Math.max(100, val);
    // Automatically suggest reasonable 100BB blind structure when changing buy-in
    const rawBb = Math.max(2, Math.round(cleanBuyIn / 100));
    const cleanSb = Math.max(1, Math.floor(rawBb / 2));
    const cleanBb = cleanSb * 2;
    updateConfig({ buyIn: cleanBuyIn, smallBlind: cleanSb, bigBlind: cleanBb });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 bg-black/30 backdrop-blur-[2px]">
      <div
        style={{
          background:
            'linear-gradient(180deg, rgba(16, 18, 26, 0.88) 0%, rgba(10, 12, 17, 0.92) 100%)',
        }}
        className="relative w-full max-w-4xl max-h-[95vh] rounded-2xl border border-gold-400/50 shadow-gold-strong text-gold-100 overflow-hidden flex flex-col"
      >
        <div className="overflow-y-auto p-5 md:p-6">
        {/* Close button if a game is already in progress */}
        {table && (
          <button
            onClick={closeSetupModal}
            className="absolute top-5 right-5 p-2 rounded-full bg-white/5 hover:bg-white/10 border border-gold-500/30 text-gold-300 transition"
            title="返回当前牌局"
          >
            <X className="w-4 h-4" />
          </button>
        )}

        {/* Header */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-5 border-b border-gold-500/25">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-gold-500/15 border border-gold-400/35 text-gold-300 text-xs font-medium tracking-widest uppercase mb-2">
              <Crown className="w-3.5 h-3.5" />
              Monte Carlo Royal Salon • VIP Hold&apos;em
            </div>
            <h1 className="text-2xl md:text-3xl font-serif font-bold tracking-wide bg-gradient-to-r from-gold-100 via-gold-300 to-gold-500 bg-clip-text text-transparent">
              蒙特卡洛皇家私人俱乐部 · 牌局定制
            </h1>
            <p className="text-xs md:text-sm text-zinc-400 mt-1">
              殿堂级 3D 第一人称沉浸视效 · WSOP 国际标准无限注规则 · DeepSeek 实时心理博弈
            </p>
          </div>

          {/* Quick 1-Click Recommended Start */}
          <button
            onClick={() =>
              startMatch({
                aiCount: 5,
                buyIn: 10000,
                smallBlind: 50,
                bigBlind: 100,
              })
            }
            className="shrink-0 inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gold-500/15 hover:bg-gold-500/25 border border-gold-400/50 text-gold-200 text-xs font-semibold transition shadow-gold"
          >
            <Sparkles className="w-4 h-4 text-gold-300" />
            一键推荐配置开局 (6-Max / $10K)
          </button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 mt-6">
          {/* Left Column: Players & Buy-in / Blinds */}
          <div className="lg:col-span-7 space-y-5">
            {/* 1. AI Opponent Count (1..8) */}
            <div className="p-4 rounded-xl bg-white/[0.03] border border-gold-500/20">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2 text-sm font-semibold text-gold-200">
                  <Users className="w-4 h-4 text-gold-400" />
                  1. 同桌 AI 对手人数
                </div>
                <span className="text-xs font-medium px-2.5 py-0.5 rounded-full bg-gold-500/20 text-gold-200 border border-gold-400/35">
                  {tableTypeLabel}
                </span>
              </div>

              {/* Quick Table Size Presets */}
              <div className="grid grid-cols-3 gap-2 mb-3">
                {[
                  { count: 1, title: '单挑桌 (2人)', sub: 'Heads-Up 特例盲注' },
                  { count: 5, title: '标准桌 (6人)', sub: '6-Max 黄金节奏' },
                  { count: 8, title: '满员桌 (9人)', sub: 'Full Ring 国际大赛' },
                ].map((preset) => (
                  <button
                    key={preset.count}
                    onClick={() => updateConfig({ aiCount: preset.count })}
                    className={`p-2.5 rounded-lg border text-left transition ${
                      config.aiCount === preset.count
                        ? 'bg-gold-500/20 border-gold-400 text-gold-100 shadow-gold'
                        : 'bg-black/35 border-white/10 text-zinc-300 hover:border-gold-500/40'
                    }`}
                  >
                    <div className="text-xs font-semibold">{preset.title}</div>
                    <div className="text-[10px] text-zinc-400 mt-0.5">{preset.sub}</div>
                  </button>
                ))}
              </div>

              {/* Exact 1..8 Number Buttons */}
              <div className="flex items-center gap-1.5">
                <span className="text-xs text-zinc-400 mr-1">精确人数:</span>
                {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => (
                  <button
                    key={n}
                    onClick={() => updateConfig({ aiCount: n })}
                    className={`flex-1 py-1.5 rounded-lg font-mono text-xs font-bold border transition ${
                      config.aiCount === n
                        ? 'bg-gradient-to-b from-gold-300 to-gold-500 text-obsidian-950 border-gold-200 shadow'
                        : 'bg-black/40 text-zinc-300 border-white/10 hover:border-gold-500/40'
                    }`}
                  >
                    {n}
                  </button>
                ))}
              </div>

              {/* Active AI Persona Roster Chips */}
              <div className="mt-3 pt-3 border-t border-white/10 flex flex-wrap gap-1.5">
                {selectedPersonas.map((p) => (
                  <span
                    key={p.id}
                    title={p.styleSummary}
                    className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-black/45 border border-gold-500/25 text-[11px] text-zinc-200"
                  >
                    <span className="w-1.5 h-1.5 rounded-full bg-gold-400" />
                    {p.name}
                    <span className="text-gold-400/80 text-[10px]">· {p.tag}</span>
                  </span>
                ))}
              </div>
            </div>

            {/* 2. Initial Buy-In & Blinds Structure */}
            <div className="p-4 rounded-xl bg-white/[0.03] border border-gold-500/20">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center gap-2 text-sm font-semibold text-gold-200">
                  <Coins className="w-4 h-4 text-gold-400" />
                  2. 初始本金 (Buy-in) 与盲注结构
                </div>
                <span className="text-xs font-mono text-gold-300">
                  筹码深度: {bbDepth} BB
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-3">
                {BUY_IN_PRESETS.map((item) => (
                  <button
                    key={item.buyIn}
                    onClick={() => handleSelectBuyInPreset(item.buyIn, item.sb, item.bb)}
                    className={`p-2 rounded-lg border text-center transition ${
                      config.buyIn === item.buyIn && config.bigBlind === item.bb
                        ? 'bg-gold-500/20 border-gold-400 text-gold-100 shadow-gold'
                        : 'bg-black/35 border-white/10 text-zinc-300 hover:border-gold-500/40'
                    }`}
                  >
                    <div className="font-mono font-bold text-sm">{item.label}</div>
                    <div className="text-[10px] text-zinc-400">{item.desc}</div>
                  </button>
                ))}
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-[11px] text-zinc-400 mb-1">
                    自定义买入本金 ($)
                  </label>
                  <input
                    type="number"
                    min={100}
                    step={100}
                    value={config.buyIn}
                    onChange={(e) => handleCustomBuyInChange(Number(e.target.value))}
                    className="w-full px-3 py-1.5 rounded-lg bg-black/55 border border-gold-500/30 text-gold-100 font-mono text-sm focus:outline-none focus:border-gold-400"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-zinc-400 mb-1">
                    小盲注 SB ($)
                  </label>
                  <input
                    type="number"
                    min={1}
                    value={config.smallBlind}
                    onChange={(e) => {
                      const sb = Math.max(1, Number(e.target.value));
                      updateConfig({
                        smallBlind: sb,
                        bigBlind: Math.max(config.bigBlind, sb * 2),
                      });
                    }}
                    className="w-full px-3 py-1.5 rounded-lg bg-black/55 border border-gold-500/30 text-gold-100 font-mono text-sm focus:outline-none focus:border-gold-400"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-zinc-400 mb-1">
                    大盲注 BB ($)
                  </label>
                  <input
                    type="number"
                    min={2}
                    value={config.bigBlind}
                    onChange={(e) =>
                      updateConfig({
                        bigBlind: Math.max(config.smallBlind * 2, Number(e.target.value)),
                      })
                    }
                    className="w-full px-3 py-1.5 rounded-lg bg-black/55 border border-gold-500/30 text-gold-100 font-mono text-sm focus:outline-none focus:border-gold-400"
                  />
                </div>
              </div>
            </div>
          </div>

          {/* Right Column: DeepSeek LLM Interface Panel & Controls Guide */}
          <div className="lg:col-span-5 flex flex-col justify-between space-y-5">
            <div className="p-4 rounded-xl bg-white/[0.03] border border-gold-500/20 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm font-semibold text-gold-200">
                  <Cpu className="w-4 h-4 text-gold-400" />
                  3. DeepSeek 实时博弈引擎
                </div>
                <button
                  onClick={verifyApi}
                  disabled={apiStatus.checking}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-gold-500/15 hover:bg-gold-500/25 border border-gold-400/35 text-[11px] text-gold-200 transition disabled:opacity-50"
                >
                  <RefreshCw
                    className={`w-3 h-3 ${apiStatus.checking ? 'animate-spin' : ''}`}
                  />
                  测试连接
                </button>
              </div>

              {/* Connection Status Indicator */}
              <div
                className={`flex items-center gap-2 px-3 py-2 rounded-lg border text-xs ${
                  apiStatus.checking
                    ? 'bg-amber-500/10 border-amber-400/30 text-amber-200'
                    : apiStatus.ok
                      ? 'bg-emerald-500/10 border-emerald-400/35 text-emerald-200'
                      : 'bg-amber-500/10 border-amber-500/30 text-amber-200'
                }`}
              >
                {apiStatus.checking ? (
                  <Loader2 className="w-4 h-4 animate-spin shrink-0" />
                ) : apiStatus.ok ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                ) : (
                  <WifiOff className="w-4 h-4 text-amber-400 shrink-0" />
                )}
                <span className="leading-snug">{apiStatus.message}</span>
              </div>

              <div>
                <label className="block text-[11px] text-zinc-400 mb-1">
                  API Base URL
                </label>
                <input
                  type="text"
                  value={config.apiBaseUrl}
                  onChange={(e) => updateConfig({ apiBaseUrl: e.target.value })}
                  className="w-full px-3 py-1.5 rounded-lg bg-black/55 border border-white/15 text-zinc-200 font-mono text-xs focus:outline-none focus:border-gold-400"
                />
              </div>

              <div>
                <label className="block text-[11px] text-zinc-400 mb-1">
                  DeepSeek API Key（支持随时更换）
                </label>
                <div className="relative">
                  <input
                    type={showApiKey ? 'text' : 'password'}
                    value={config.apiKey}
                    onChange={(e) => updateConfig({ apiKey: e.target.value })}
                    placeholder="sk-..."
                    className="w-full pl-3 pr-9 py-1.5 rounded-lg bg-black/55 border border-white/15 text-gold-200 font-mono text-xs focus:outline-none focus:border-gold-400"
                  />
                  <button
                    type="button"
                    onClick={() => setShowApiKey((v) => !v)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-gold-300"
                  >
                    {showApiKey ? (
                      <EyeOff className="w-3.5 h-3.5" />
                    ) : (
                      <Eye className="w-3.5 h-3.5" />
                    )}
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-[11px] text-zinc-400 mb-1">
                  调用模型 (Model)
                </label>
                <input
                  type="text"
                  value={config.model}
                  onChange={(e) => updateConfig({ model: e.target.value })}
                  className="w-full px-3 py-1.5 rounded-lg bg-black/55 border border-white/15 text-zinc-200 font-mono text-xs focus:outline-none focus:border-gold-400"
                />
              </div>

              <div className="text-[11px] text-zinc-400 leading-relaxed pt-1">
                ✦ <strong className="text-gold-300">严格防作弊信息隔离</strong>：每位 AI 仅接收其自身底牌与桌面公开历史，绝无法获知您的底牌。
              </div>
            </div>

            {/* FPV Interactive Tips & Primary Launch Button */}
            <div className="space-y-3">
              <div className="p-3 rounded-xl bg-gold-500/[0.06] border border-gold-500/20 text-[11px] text-zinc-300 space-y-1">
                <div className="text-gold-300 font-semibold">第一人称牌桌交互指南：</div>
                <div>• <span className="text-gold-200">偷看底牌</span>：鼠标移至面前底牌，或按住 <kbd className="px-1.5 py-0.5 rounded bg-black/60 border border-gold-500/30 font-mono text-[10px]">Space</kbd> / <kbd className="px-1.5 py-0.5 rounded bg-black/60 border border-gold-500/30 font-mono text-[10px]">E</kbd> 掀起牌角</div>
                <div>• <span className="text-gold-200">自由转头</span>：按住鼠标拖拽或 <kbd className="px-1.5 py-0.5 rounded bg-black/60 border border-gold-500/30 font-mono text-[10px]">WASD</kbd> 环视大厅、吊灯与对手</div>
                <div>• <span className="text-gold-200">前倾聚焦</span>：按 <kbd className="px-1.5 py-0.5 rounded bg-black/60 border border-gold-500/30 font-mono text-[10px]">F</kbd> 键聚焦看清中央公共牌与底池筹码</div>
              </div>

              <button
                onClick={() => startMatch()}
                className="w-full py-3.5 px-6 rounded-xl bg-gradient-to-r from-gold-600 via-gold-400 to-gold-500 hover:from-gold-500 hover:via-gold-300 hover:to-gold-400 text-obsidian-950 font-bold text-base tracking-wider shadow-gold-strong flex items-center justify-center gap-2.5 transition transform active:scale-[0.99]"
              >
                <Play className="w-5 h-5 fill-current" />
                正式落座发牌 · 开始博弈
              </button>
            </div>
          </div>
        </div>
        </div>
      </div>
    </div>
  );
}
