import { evaluateBestHand } from '../poker/evaluator';
import { getPositionLabel, getTotalPot, sanitizeAction, TableEngineState } from '../poker/engine';
import {
  AiPersona,
  Card,
  LegalActionBounds,
  PlayerActionType,
  PotSlice,
  Street,
} from '../poker/types';

export const DEFAULT_DEEPSEEK_API_KEY: string =
  import.meta.env.VITE_DEEPSEEK_API_KEY ?? '';
export const DEFAULT_DEEPSEEK_BASE_URL = 'https://api.deepseek.com';
export const DEFAULT_DEEPSEEK_MODEL = 'deepseek-chat';

/**
 * Strictly isolated public + self-only state sent to DeepSeek.
 * Structurally CANNOT contain any opponent's holeCards.
 */
export interface IsolatedAiObservation {
  handNumber: number;
  street: Street;
  blinds: { smallBlind: number; bigBlind: number };
  mySeatIndex: number;
  myName: string;
  myPosition: string;
  myHoleCards: string[]; // ONLY this AI's own 2 hole cards
  myCurrentMadeHand: string;
  myChipsRemaining: number;
  myBetThisStreet: number;
  communityCards: string[];
  totalPot: number;
  pots: PotSlice[];
  currentHighestStreetBet: number;
  publicTableSeats: {
    seatIndex: number;
    name: string;
    position: string;
    personaStyle: string;
    chipsRemaining: number;
    betThisStreet: number;
    status: string;
    lastAction?: string;
  }[];
  handBettingHistory: {
    street: Street;
    player: string;
    position: string;
    action: string;
    amountAdded: number;
    streetTotal: number;
  }[];
  legalActions: {
    allowedActions: PlayerActionType[];
    toCall: number;
    minRaiseTo: number | null;
    maxRaiseTo: number | null;
    allInTo: number | null;
  };
}

export interface AiDecisionResult {
  action: PlayerActionType;
  targetStreetBet: number;
  thought: string;
  tableTalk?: string;
  source: 'deepseek' | 'fallback';
  latencyMs: number;
}

function formatCard(c: Card): string {
  return `${c.rankLabel}${c.suitSymbol}`;
}

export function buildIsolatedObservation(
  state: TableEngineState,
  seatIndex: number
): IsolatedAiObservation {
  const me = state.players[seatIndex];
  const legal = getLegalActionsForPrompt(state, seatIndex);
  const fundedSeats = state.players
    .filter((p) => p.status !== 'out' || p.totalCommitted > 0)
    .map((p) => p.seatIndex);

  const myEval = evaluateBestHand([...me.holeCards, ...state.communityCards]);

  const allowedActions: PlayerActionType[] = [];
  if (legal.bounds.canCheck) allowedActions.push('check');
  if (legal.bounds.canCall) {
    allowedActions.push('fold');
    allowedActions.push('call');
  }
  if (legal.bounds.canRaise) allowedActions.push('raise');
  if (legal.bounds.canAllIn) allowedActions.push('all_in');

  return {
    handNumber: state.handNumber,
    street: state.street,
    blinds: { smallBlind: state.smallBlind, bigBlind: state.bigBlind },
    mySeatIndex: seatIndex,
    myName: me.name,
    myPosition: getPositionLabel(
      seatIndex,
      state.dealerSeat,
      state.sbSeat,
      state.bbSeat,
      fundedSeats
    ),
    myHoleCards: me.holeCards.map(formatCard),
    myCurrentMadeHand: myEval.summaryZh,
    myChipsRemaining: me.chips,
    myBetThisStreet: me.betThisStreet,
    communityCards: state.communityCards.map(formatCard),
    totalPot: getTotalPot(state.players),
    pots: state.pots,
    currentHighestStreetBet: state.currentBet,
    publicTableSeats: state.players
      .filter((p) => p.status !== 'out' || p.totalCommitted > 0)
      .map((p) => ({
        seatIndex: p.seatIndex,
        name: p.name,
        position: getPositionLabel(
          p.seatIndex,
          state.dealerSeat,
          state.sbSeat,
          state.bbSeat,
          fundedSeats
        ),
        personaStyle: p.isHuman ? '人类VIP玩家' : (p.persona?.tag ?? '职业牌手'),
        chipsRemaining: p.chips,
        betThisStreet: p.betThisStreet,
        status: p.status,
        lastAction: p.lastActionLabel,
      })),
    handBettingHistory: state.actionHistory.map((h) => ({
      street: h.street,
      player: h.playerName,
      position: h.positionLabel,
      action: h.action,
      amountAdded: h.amount,
      streetTotal: h.totalStreetBet,
    })),
    legalActions: {
      allowedActions,
      toCall: legal.bounds.callAmount,
      minRaiseTo: legal.bounds.canRaise ? legal.bounds.minRaiseTo : null,
      maxRaiseTo: legal.bounds.canRaise ? legal.bounds.maxRaiseTo : null,
      allInTo: legal.bounds.canAllIn ? legal.bounds.allInTo : null,
    },
  };
}

import { getLegalActions } from '../poker/engine';
function getLegalActionsForPrompt(state: TableEngineState, seatIndex: number) {
  return { bounds: getLegalActions(state, seatIndex) };
}

function resolveEndpointCandidates(apiBaseUrl: string): string[] {
  const clean = apiBaseUrl.trim().replace(/\/+$/, '');
  const direct = clean.endsWith('/chat/completions') ? clean : `${clean}/chat/completions`;

  // If using official DeepSeek domain on browser localhost, try Vite proxy first, then direct HTTPS CORS
  if (
    typeof window !== 'undefined' &&
    clean === 'https://api.deepseek.com' &&
    (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')
  ) {
    return ['/api/deepseek/chat/completions', direct];
  }
  return [direct];
}

export async function testDeepSeekConnection(
  apiBaseUrl: string,
  apiKey: string,
  model: string
): Promise<{ ok: boolean; latencyMs: number; message: string }> {
  const start = performance.now();
  const endpoints = resolveEndpointCandidates(apiBaseUrl);
  let lastError = '未知网络错误';

  for (const url of endpoints) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 8000);
      const res = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${apiKey.trim()}`,
        },
        body: JSON.stringify({
          model: model.trim() || DEFAULT_DEEPSEEK_MODEL,
          messages: [{ role: 'user', content: 'Return JSON: {"ready":true}' }],
          response_format: { type: 'json_object' },
          max_tokens: 16,
          temperature: 0.2,
        }),
        signal: ctrl.signal,
      });
      clearTimeout(timer);

      if (!res.ok) {
        if (res.status === 404 && url.startsWith('/api/deepseek')) {
          continue; // Try direct HTTPS endpoint next
        }
        const errText = await res.text();
        lastError = `HTTP ${res.status}: ${errText.slice(0, 80)}`;
        continue;
      }

      const latencyMs = Math.round(performance.now() - start);
      return {
        ok: true,
        latencyMs,
        message: `DeepSeek 实时引擎已连通 (${latencyMs}ms)`,
      };
    } catch (err) {
      lastError = err instanceof Error ? err.message : String(err);
    }
  }

  return {
    ok: false,
    latencyMs: Math.round(performance.now() - start),
    message: `连接异常（已启用本地智能策略兜底）：${lastError}`,
  };
}

/**
 * Call DeepSeek LLM for real-time poker decision with strict anti-cheat isolation & rule sanitization.
 */
export async function requestAiPokerDecision(
  state: TableEngineState,
  seatIndex: number,
  config: { apiKey: string; apiBaseUrl: string; model: string }
): Promise<AiDecisionResult> {
  const start = performance.now();
  const player = state.players[seatIndex];
  const persona = player.persona!;
  const legal = getLegalActions(state, seatIndex);
  const observation = buildIsolatedObservation(state, seatIndex);

  const systemMessage = `${persona.systemPrompt}

你正在蒙特卡洛皇家私人俱乐部参加一场国际标准无限注德州扑克（No-Limit Texas Hold'em）。
请严格基于你自己的两张底牌、公共牌、底池赔率、位置、筹码深度以及对手下注历史做出最优且符合你人设风格的决策。
注意：
1. 当 canCheck 为 true（即 toCall === 0）时，绝不要选择 fold。
2. 如果选择 "raise"，amount 必须填写【本轮你的总下注额（Raise To）】，范围在 [${observation.legalActions.minRaiseTo ?? 0}, ${observation.legalActions.maxRaiseTo ?? 0}] 之间。
3. table_talk 仅在关键重注、诈唬、全下或精彩跟注时偶尔输出一句简短克制、符合角色气质的中文台词（不超过18个字）；普通小底池常规动作请留空字符串 ""。
4. 必须严格输出合法的 JSON 对象，格式如下：
{
  "action": "fold" | "check" | "call" | "raise" | "all_in",
  "amount": 整数金额,
  "thought": "1-2句简短中文内心博弈分析（包含手牌评估、赔率或读牌推理）",
  "table_talk": "可选简短中文牌桌台词或空字符串"
}`;

  const endpoints = resolveEndpointCandidates(config.apiBaseUrl);

  if (config.apiKey && config.apiKey.trim().length > 8) {
    for (const url of endpoints) {
      try {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), 11000);

        const res = await fetch(url, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${config.apiKey.trim()}`,
          },
          body: JSON.stringify({
            model: config.model.trim() || DEFAULT_DEEPSEEK_MODEL,
            messages: [
              { role: 'system', content: systemMessage },
              {
                role: 'user',
                content: `当前牌局你可见的合法信息如下（JSON）：\n${JSON.stringify(observation)}`,
              },
            ],
            response_format: { type: 'json_object' },
            temperature: 0.65,
            max_tokens: 240,
          }),
          signal: ctrl.signal,
        });

        clearTimeout(timer);

        if (!res.ok) {
          if (res.status === 404 && url.startsWith('/api/deepseek')) {
            continue;
          }
          throw new Error(`HTTP ${res.status}`);
        }

        const data = await res.json();
        const content: string = data?.choices?.[0]?.message?.content ?? '{}';
        const parsed = JSON.parse(content);

        const rawAction = String(parsed.action || 'check').toLowerCase() as PlayerActionType;
        let rawAmount = Number(parsed.amount ?? 0);
        if (!Number.isFinite(rawAmount)) rawAmount = 0;

        // If LLM accidentally passed raise increment instead of raise-to total, normalize cleanly
        if (
          rawAction === 'raise' &&
          legal.canRaise &&
          rawAmount > 0 &&
          rawAmount < legal.minRaiseTo &&
          state.currentBet + rawAmount >= legal.minRaiseTo
        ) {
          rawAmount = state.currentBet + rawAmount;
        }

        const sanitized = sanitizeAction(state, seatIndex, rawAction, rawAmount);
        const latencyMs = Math.round(performance.now() - start);

        const thought =
          typeof parsed.thought === 'string' && parsed.thought.trim().length > 0
            ? parsed.thought.trim()
            : `评估手牌 ${observation.myCurrentMadeHand} 与底池赔率后执行 ${sanitized.action}。`;

        const tableTalk =
          typeof parsed.table_talk === 'string' && parsed.table_talk.trim().length > 0
            ? parsed.table_talk.trim().slice(0, 28)
            : undefined;

        return {
          action: sanitized.action,
          targetStreetBet: sanitized.targetStreetBet,
          thought,
          tableTalk,
          source: 'deepseek',
          latencyMs,
        };
      } catch {
        // Continue to next endpoint candidate or smooth local fallback
      }
    }
  }

  return computeLocalFallbackDecision(state, seatIndex, persona, legal, start);
}

/**
 * High-IQ persona-calibrated local fallback decision engine (guarantees zero deadlocks on network hiccups).
 */
function computeLocalFallbackDecision(
  state: TableEngineState,
  seatIndex: number,
  persona: AiPersona,
  legal: LegalActionBounds,
  startTime: number
): AiDecisionResult {
  const player = state.players[seatIndex];
  const evalHand = evaluateBestHand([...player.holeCards, ...state.communityCards]);
  const pot = Math.max(state.bigBlind, getTotalPot(state.players));
  const toCall = legal.callAmount;
  const potOdds = toCall > 0 ? toCall / (pot + toCall) : 0;

  // Compute normalized hand strength 0..1
  let strength = 0.35;
  if (state.street === 'preflop') {
    const [c1, c2] = [...player.holeCards].sort((a, b) => b.rank - a.rank);
    const isPair = c1.rank === c2.rank;
    const isSuited = c1.suit === c2.suit;
    const gap = c1.rank - c2.rank;
    if (isPair) {
      strength = 0.54 + ((c1.rank - 2) / 12) * 0.44;
    } else {
      strength =
        ((c1.rank + c2.rank - 4) / 24) * 0.62 +
        (isSuited ? 0.08 : 0) +
        (gap <= 2 ? 0.07 : 0);
    }
  } else {
    const catScores: Record<number, number> = {
      1: 0.24,
      2: 0.54,
      3: 0.74,
      4: 0.83,
      5: 0.89,
      6: 0.92,
      7: 0.96,
      8: 0.99,
      9: 1.0,
      10: 1.0,
    };
    strength = catScores[evalHand.category] ?? 0.3;
    if (evalHand.category === 2) {
      const topBoardRank = Math.max(...state.communityCards.map((c) => c.rank), 2);
      if ((evalHand.tiebreakers[0] ?? 0) >= topBoardRank) {
        strength += 0.12; // Top pair or overpair
      }
    }
  }

  const rng = Math.random();
  const entryThreshold = 0.22 + persona.tightness * 0.32;
  const raiseThreshold = 0.68 - persona.aggression * 0.22;
  const shouldBluff = rng < persona.bluffFreq * 0.28 && state.currentBet <= state.bigBlind * 3;

  let chosenAction: PlayerActionType = 'check';
  let targetBet = player.betThisStreet;

  if ((strength >= raiseThreshold || shouldBluff) && legal.canRaise) {
    const sizingMult = 0.55 + persona.aggression * 0.45;
    const desired = Math.round(state.currentBet + pot * sizingMult);
    const sanitized = sanitizeAction(state, seatIndex, 'raise', desired);
    chosenAction = sanitized.action;
    targetBet = sanitized.targetStreetBet;
  } else if (strength >= 0.92 && legal.canAllIn && rng < persona.aggression * 0.45) {
    chosenAction = 'all_in';
    targetBet = legal.allInTo;
  } else if (legal.canCheck) {
    chosenAction = 'check';
    targetBet = player.betThisStreet;
  } else if (strength >= Math.max(entryThreshold * 0.85, potOdds + 0.08)) {
    const sanitized = sanitizeAction(state, seatIndex, 'call');
    chosenAction = sanitized.action;
    targetBet = sanitized.targetStreetBet;
  } else {
    chosenAction = 'fold';
    targetBet = player.betThisStreet;
  }

  const pickTalk = (arr: string[], prob: number) =>
    arr.length > 0 && Math.random() < prob
      ? arr[Math.floor(Math.random() * arr.length)]
      : undefined;

  let tableTalk: string | undefined;
  if (chosenAction === 'all_in') tableTalk = pickTalk(persona.sampleTalks.allIn, 0.85);
  else if (chosenAction === 'raise') tableTalk = pickTalk(persona.sampleTalks.raise, 0.35);
  else if (chosenAction === 'call' && toCall >= state.bigBlind * 4)
    tableTalk = pickTalk(persona.sampleTalks.call, 0.28);

  return {
    action: chosenAction,
    targetStreetBet: targetBet,
    thought: `[本地策略兜底] 当前牌力评估为 ${evalHand.summaryZh}（强度 ${(strength * 100).toFixed(0)}%），结合底池赔率 ${(potOdds * 100).toFixed(0)}% 与 ${persona.tag} 风格执行 ${chosenAction}。`,
    tableTalk,
    source: 'fallback',
    latencyMs: Math.round(performance.now() - startTime),
  };
}
