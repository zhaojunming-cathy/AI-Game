import { BrainCircuit, Lock, ScrollText, Sparkles, X } from 'lucide-react';
import { useState } from 'react';
import { Card, Street } from '../poker/types';
import { useGameStore } from '../store/gameStore';

const STREET_LABELS: Record<Street, string> = {
  idle: '准备中',
  preflop: '翻牌前 Pre-Flop',
  flop: '翻牌圈 Flop',
  turn: '转牌圈 Turn',
  river: '河牌圈 River',
  showdown: '摊牌结算 Showdown',
};

function MiniCardBadge({ card }: { card: Card }) {
  const isRed = card.suit === 'hearts' || card.suit === 'diamonds';
  return (
    <span
      className={`inline-flex items-center px-1.5 py-0.5 rounded bg-[#FAF6EC] font-mono font-bold text-xs shadow-sm ${
        isRed ? 'text-[#B81D28]' : 'text-[#15171C]'
      }`}
    >
      {card.rankLabel}
      {card.suitSymbol}
    </span>
  );
}

export function ReviewDrawer() {
  const isOpen = useGameStore((s) => s.isLogDrawerOpen);
  const toggleLogDrawer = useGameStore((s) => s.toggleLogDrawer);
  const table = useGameStore((s) => s.table);
  const aiThoughtLogs = useGameStore((s) => s.aiThoughtLogs);

  const [tab, setTab] = useState<'thoughts' | 'actions'>('thoughts');

  if (!isOpen || !table) return null;

  const isCurrentHandFinished = table.street === 'showdown';
  const visibleThoughts = aiThoughtLogs
    .filter((log) => isCurrentHandFinished || log.handNumber < table.handNumber)
    .slice()
    .reverse();

  const lockedCurrentHandCount = isCurrentHandFinished
    ? 0
    : aiThoughtLogs.filter((log) => log.handNumber === table.handNumber).length;

  return (
    <div
      style={{
        background:
          'linear-gradient(180deg, rgba(14, 16, 23, 0.98) 0%, rgba(9, 10, 15, 0.99) 100%)',
      }}
      className="fixed top-16 right-4 bottom-24 z-40 w-[390px] max-w-[calc(100vw-2rem)] rounded-2xl border border-gold-400/55 shadow-gold-strong flex flex-col overflow-hidden text-gold-100"
    >
      {/* Header */}
      <div className="px-4 py-3 border-b border-gold-500/30 flex items-center justify-between bg-black/45">
        <div className="flex items-center gap-2">
          <BrainCircuit className="w-4 h-4 text-gold-400" />
          <span className="font-serif font-bold text-sm tracking-wide text-gold-200">
            赛后 AI 博弈心理复盘 & 牌局日志
          </span>
        </div>
        <button
          onClick={() => toggleLogDrawer(false)}
          className="p-1.5 rounded-lg hover:bg-white/10 text-zinc-300 hover:text-gold-200 transition"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Tabs */}
      <div className="grid grid-cols-2 p-1.5 gap-1.5 bg-black/55 border-b border-white/10">
        <button
          onClick={() => setTab('thoughts')}
          className={`py-1.5 px-3 rounded-lg text-xs font-semibold flex items-center justify-center gap-1.5 transition ${
            tab === 'thoughts'
              ? 'bg-gold-500/25 text-gold-100 border border-gold-400/55'
              : 'text-zinc-400 hover:text-zinc-200'
          }`}
        >
          <Sparkles className="w-3.5 h-3.5" />
          DeepSeek 心理复盘 ({visibleThoughts.length})
        </button>
        <button
          onClick={() => setTab('actions')}
          className={`py-1.5 px-3 rounded-lg text-xs font-semibold flex items-center justify-center gap-1.5 transition ${
            tab === 'actions'
              ? 'bg-gold-500/25 text-gold-100 border border-gold-400/55'
              : 'text-zinc-400 hover:text-zinc-200'
          }`}
        >
          <ScrollText className="w-3.5 h-3.5" />
          本局下注记录 ({table.actionHistory.length})
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
        {tab === 'thoughts' ? (
          <>
            {!isCurrentHandFinished && (
              <div className="p-3 rounded-xl bg-amber-950/70 border border-amber-400/40 flex items-start gap-2.5 text-xs text-amber-100">
                <Lock className="w-4 h-4 shrink-0 mt-0.5 text-amber-300" />
                <div>
                  <div className="font-semibold">
                    第 #{table.handNumber} 手进行中 · 防作弊加密锁定 ({lockedCurrentHandCount} 条思考已记录)
                  </div>
                  <div className="text-[11px] text-amber-200/85 mt-0.5">
                    为确保真实德州博弈体验，本手牌结束进入结算后将立即解锁 AI 当时的底牌与 DeepSeek 真实心理活动。
                  </div>
                </div>
              </div>
            )}

            {visibleThoughts.length === 0 ? (
              <div className="text-center py-12 text-xs text-zinc-400">
                本手牌结算后即可在此查看每位 AI 对手当时的真实底牌与内心博弈逻辑。
              </div>
            ) : (
              visibleThoughts.map((item) => (
                <div
                  key={item.id}
                  className="p-3.5 rounded-xl bg-[#141722] border border-gold-500/30 space-y-2 shadow"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-gold-200">
                        {item.playerName}
                      </span>
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-gold-500/20 text-gold-300 border border-gold-500/25">
                        {item.personaTag}
                      </span>
                    </div>
                    <span className="text-[10px] font-mono text-zinc-300">
                      #{item.handNumber} · {STREET_LABELS[item.street]}
                    </span>
                  </div>

                  {/* Snapshot of AI's actual hole cards & decision */}
                  <div className="flex items-center justify-between bg-black/55 px-2.5 py-1.5 rounded-lg border border-white/10">
                    <div className="flex items-center gap-1.5">
                      <span className="text-[11px] text-zinc-300">手牌:</span>
                      {item.holeCards.map((c) => (
                        <MiniCardBadge key={c.id} card={c} />
                      ))}
                    </div>
                    <div className="text-xs font-mono font-semibold text-amber-300 uppercase">
                      {item.action}
                      {item.amount > 0 ? ` ($${item.amount.toLocaleString()})` : ''}
                    </div>
                  </div>

                  {/* Inner Thought Monologue */}
                  <p className="text-xs text-zinc-100 leading-relaxed">
                    <span className="text-gold-400 font-semibold">内心博弈：</span>
                    {item.thought}
                  </p>

                  {item.tableTalk && (
                    <div className="text-[11px] italic text-gold-300">
                      牌桌台词：“{item.tableTalk}”
                    </div>
                  )}

                  <div className="flex items-center justify-between text-[10px] text-zinc-300/80 pt-1.5 border-t border-white/10">
                    <span className="text-emerald-300/90 font-medium">
                      驱动源:{' '}
                      {item.source === 'deepseek'
                        ? 'DeepSeek 官方实时推理'
                        : '本地策略容错引擎'}
                    </span>
                    <span className="font-mono">耗时 {item.latencyMs}ms</span>
                  </div>
                </div>
              ))
            )}
          </>
        ) : (
          <div className="space-y-1.5">
            {table.actionHistory.map((act) => (
              <div
                key={act.seq}
                className="flex items-center justify-between px-3 py-2 rounded-lg bg-[#141722] border border-white/10 text-xs"
              >
                <div className="flex items-center gap-2">
                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-gold-500/20 text-gold-300 font-mono">
                    {act.positionLabel}
                  </span>
                  <span className="font-medium text-zinc-100">{act.playerName}</span>
                  <span className="text-[10px] text-zinc-400">
                    ({STREET_LABELS[act.street].split(' ')[0]})
                  </span>
                </div>
                <div className="font-mono text-right">
                  <span
                    className={
                      act.action === 'fold'
                        ? 'text-zinc-400'
                        : act.action === 'all_in'
                          ? 'text-rose-400 font-bold'
                          : act.action === 'raise'
                            ? 'text-amber-300 font-semibold'
                            : 'text-emerald-300'
                    }
                  >
                    {act.action.toUpperCase()}
                    {act.amount > 0 ? ` +$${act.amount.toLocaleString()}` : ''}
                  </span>
                  <span className="text-[10px] text-zinc-400 ml-2">
                    池:${act.potAfter.toLocaleString()}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
