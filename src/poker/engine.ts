import {
  compareEvaluatedHands,
  createDeck,
  evaluateBestHand,
  shuffleDeck,
} from './evaluator';
import { AI_PERSONAS } from './personas';
import {
  Card,
  EvaluatedHand,
  GameConfig,
  HandActionRecord,
  LegalActionBounds,
  PlayerActionType,
  PlayerState,
  PotAward,
  PotSlice,
  ShowdownSummary,
  Street,
} from './types';

export interface TableEngineState {
  handNumber: number;
  street: Street;
  players: PlayerState[];
  dealerSeat: number; // index into players[]
  sbSeat: number;
  bbSeat: number;
  actingSeat: number | null; // index into players[]
  smallBlind: number;
  bigBlind: number;
  deck: Card[];
  burnCards: Card[];
  communityCards: Card[];
  currentBet: number;
  lastFullBet: number;
  lastFullRaiseIncrement: number;
  fullRaiseSeq: number;
  lastRiverAggressorSeat: number | null;
  pots: PotSlice[];
  actionHistory: HandActionRecord[];
  showdown: ShowdownSummary | null;
  isAllInRunout: boolean;
}

/**
 * Balanced clockwise physical slot mapping (0 is always South/Human FPV; 1..8 wrap clockwise around oval table).
 */
export function getBalancedTableSlots(aiCount: number): number[] {
  // Prioritizes front-facing Northern/Upper arc (Slots 3, 4, 5, 6) so seated AI opponents are
  // directly visible across the table in the player's default FPV camera view (including 6-Max)!
  const presets: Record<number, number[]> = {
    1: [0, 4],
    2: [0, 4, 5],
    3: [0, 3, 4, 5],
    4: [0, 3, 4, 5, 6],
    5: [0, 3, 4, 5, 6, 7],
    6: [0, 2, 3, 4, 5, 6, 7],
    7: [0, 1, 2, 3, 4, 5, 6, 7],
    8: [0, 1, 2, 3, 4, 5, 6, 7, 8],
  };
  return presets[Math.max(1, Math.min(8, aiCount))] ?? presets[5];
}

export function createInitialPlayers(config: GameConfig): PlayerState[] {
  const slots = getBalancedTableSlots(config.aiCount);
  const players: PlayerState[] = [
    {
      id: 'human',
      seatIndex: 0,
      totalSeatSlot: 0,
      name: '您 (VIP 主席)',
      isHuman: true,
      chips: config.buyIn,
      betThisStreet: 0,
      totalCommitted: 0,
      holeCards: [],
      cardsRevealed: false,
      status: 'active',
      lastActedFullRaiseSeq: -1,
      isThinking: false,
    },
  ];

  for (let i = 0; i < config.aiCount; i++) {
    const persona = AI_PERSONAS[i % AI_PERSONAS.length];
    players.push({
      id: `ai_${persona.id}`,
      seatIndex: i + 1,
      totalSeatSlot: slots[i + 1],
      name: persona.name,
      isHuman: false,
      persona,
      chips: config.buyIn,
      betThisStreet: 0,
      totalCommitted: 0,
      holeCards: [],
      cardsRevealed: false,
      status: 'active',
      lastActedFullRaiseSeq: -1,
      isThinking: false,
    });
  }

  return players;
}

/**
 * Find next seat clockwise starting after `fromSeat` matching predicate.
 */
export function findNextSeat(
  players: PlayerState[],
  fromSeat: number,
  predicate: (p: PlayerState) => boolean
): number {
  const n = players.length;
  for (let offset = 1; offset <= n; offset++) {
    const idx = (fromSeat + offset) % n;
    if (predicate(players[idx])) return idx;
  }
  return -1;
}

export function getPositionLabel(
  seatIndex: number,
  dealerSeat: number,
  sbSeat: number,
  bbSeat: number,
  fundedSeats: number[]
): string {
  if (fundedSeats.length === 2) {
    if (seatIndex === dealerSeat) return 'BTN / SB';
    if (seatIndex === bbSeat) return 'BB';
  }
  if (seatIndex === dealerSeat) return 'BTN';
  if (seatIndex === sbSeat) return 'SB';
  if (seatIndex === bbSeat) return 'BB';

  const bbPos = fundedSeats.indexOf(bbSeat);
  const myPos = fundedSeats.indexOf(seatIndex);
  if (bbPos === -1 || myPos === -1) return 'SEAT';
  const orderAfterBb = (myPos - bbPos + fundedSeats.length) % fundedSeats.length;
  const distBeforeBtn =
    (fundedSeats.indexOf(dealerSeat) - myPos + fundedSeats.length) % fundedSeats.length;

  if (distBeforeBtn === 1) return 'CO';
  if (distBeforeBtn === 2 && fundedSeats.length >= 6) return 'HJ';
  if (orderAfterBb === 1) return 'UTG';
  if (orderAfterBb === 2) return 'UTG+1';
  return 'MP';
}

/**
 * Refund any uncalled excess chips on the table if one player committed strictly more
 * than every other player (both active and folded) and betting is over.
 */
export function refundUncalledExcess(players: PlayerState[]): {
  players: PlayerState[];
  refundedPlayerId?: string;
  refundAmount: number;
} {
  const sortedByCommit = [...players].sort((a, b) => b.totalCommitted - a.totalCommitted);
  if (sortedByCommit.length < 2) {
    return { players, refundAmount: 0 };
  }
  const top = sortedByCommit[0];
  const second = sortedByCommit[1];
  const excess = top.totalCommitted - second.totalCommitted;
  if (excess > 0 && top.status !== 'folded') {
    const nextPlayers = players.map((p) => {
      if (p.id !== top.id) return p;
      const newChips = p.chips + excess;
      return {
        ...p,
        chips: newChips,
        totalCommitted: p.totalCommitted - excess,
        betThisStreet: Math.max(0, p.betThisStreet - excess),
        status: p.status === 'all_in' && newChips > 0 ? ('active' as const) : p.status,
      };
    });
    return {
      players: nextPlayers,
      refundedPlayerId: top.id,
      refundAmount: excess,
    };
  }
  return { players, refundAmount: 0 };
}

/**
 * Compute WSOP Main Pot & Multi-way Side Pots from players' `totalCommitted`.
 */
export function calculateSidePots(players: PlayerState[]): PotSlice[] {
  const contributors = players.filter((p) => p.totalCommitted > 0);
  if (contributors.length === 0) return [];

  const levels = Array.from(new Set(contributors.map((p) => p.totalCommitted))).sort(
    (a, b) => a - b
  );

  const rawSlices: { amount: number; eligibleIds: string[] }[] = [];
  let prev = 0;

  for (const level of levels) {
    const delta = level - prev;
    if (delta <= 0) continue;

    const matchingContributors = contributors.filter((p) => p.totalCommitted >= level);
    const sliceAmount = delta * matchingContributors.length;
    const eligibleIds = matchingContributors
      .filter((p) => p.status !== 'folded' && p.status !== 'out')
      .map((p) => p.id)
      .sort();

    // If all contributors at this slice folded (rare edge case), fallback to all non-folded players
    const finalEligible =
      eligibleIds.length > 0
        ? eligibleIds
        : players
            .filter((p) => p.status !== 'folded' && p.status !== 'out')
            .map((p) => p.id)
            .sort();

    rawSlices.push({ amount: sliceAmount, eligibleIds: finalEligible });
    prev = level;
  }

  // Merge adjacent slices that share the exact same eligible winner set
  const merged: { amount: number; eligibleIds: string[] }[] = [];
  for (const slice of rawSlices) {
    const last = merged[merged.length - 1];
    if (last && last.eligibleIds.join(',') === slice.eligibleIds.join(',')) {
      last.amount += slice.amount;
    } else {
      merged.push({ amount: slice.amount, eligibleIds: [...slice.eligibleIds] });
    }
  }

  return merged.map((m, idx) => ({
    id: idx === 0 ? 'main_pot' : `side_pot_${idx}`,
    label: idx === 0 ? '主池' : `边池 ${idx}`,
    amount: m.amount,
    eligiblePlayerIds: m.eligibleIds,
  }));
}

export function getTotalPot(players: PlayerState[]): number {
  return players.reduce((sum, p) => sum + p.totalCommitted, 0);
}

/**
 * Return contested side pots ONLY when an All-in has actually created >= 2 distinct multi-player pots.
 * Prevents mid-street uncalled/unmatched action bets from displaying fake temporary side pots in HUD.
 */
export function getContestedSidePotsForHud(players: PlayerState[]): PotSlice[] {
  const hasAllIn = players.some((p) => p.status === 'all_in');
  if (!hasAllIn) return [];
  const raw = calculateSidePots(players).filter((p) => p.eligiblePlayerIds.length >= 2);
  return raw.length >= 2 ? raw : [];
}

/**
 * Start a brand new hand following WSOP / TDA rules (including 2-player Heads-Up exception).
 */
export function startNewHand(
  prevPlayers: PlayerState[],
  prevDealerSeat: number,
  handNumber: number,
  smallBlind: number,
  bigBlind: number,
  customDeck?: Card[]
): TableEngineState {
  const players: PlayerState[] = prevPlayers.map((p) => ({
    ...p,
    betThisStreet: 0,
    totalCommitted: 0,
    holeCards: [],
    cardsRevealed: false,
    status: p.chips > 0 ? 'active' : 'out',
    lastActedFullRaiseSeq: -1,
    lastAction: undefined,
    lastActionAmount: undefined,
    lastActionLabel: undefined,
    isThinking: false,
    tableTalk: undefined,
  }));

  const fundedSeats = players.filter((p) => p.chips > 0).map((p) => p.seatIndex);
  if (fundedSeats.length < 2) {
    throw new Error('At least 2 funded players are required to start a hand.');
  }

  const dealerSeat =
    prevDealerSeat < 0
      ? fundedSeats[0]
      : findNextSeat(players, prevDealerSeat, (p) => p.chips > 0);

  const isHeadsUp = fundedSeats.length === 2;
  // Heads-Up WSOP exception: Dealer IS Small Blind!
  const sbSeat = isHeadsUp
    ? dealerSeat
    : findNextSeat(players, dealerSeat, (p) => p.chips > 0);
  const bbSeat = findNextSeat(players, sbSeat, (p) => p.chips > 0);

  const deck = customDeck ? [...customDeck] : shuffleDeck(createDeck());

  // Deal 2 hole cards clockwise starting left of Dealer, 1 card at a time in 2 passes
  const dealOrder: number[] = [];
  let cursor = dealerSeat;
  for (let i = 0; i < fundedSeats.length; i++) {
    cursor = findNextSeat(players, cursor, (p) => p.chips > 0);
    dealOrder.push(cursor);
  }
  for (let pass = 0; pass < 2; pass++) {
    for (const seat of dealOrder) {
      const card = deck.shift()!;
      players[seat].holeCards.push(card);
    }
  }

  const actionHistory: HandActionRecord[] = [];

  // Post Small Blind
  const sbPlayer = players[sbSeat];
  const sbAmount = Math.min(smallBlind, sbPlayer.chips);
  sbPlayer.chips -= sbAmount;
  sbPlayer.betThisStreet = sbAmount;
  sbPlayer.totalCommitted = sbAmount;
  if (sbPlayer.chips === 0) sbPlayer.status = 'all_in';
  sbPlayer.lastAction = 'sb';
  sbPlayer.lastActionAmount = sbAmount;
  sbPlayer.lastActionLabel = `小盲 $${sbAmount}`;

  actionHistory.push({
    seq: 1,
    street: 'preflop',
    playerId: sbPlayer.id,
    playerName: sbPlayer.name,
    positionLabel: getPositionLabel(sbSeat, dealerSeat, sbSeat, bbSeat, fundedSeats),
    action: 'sb',
    amount: sbAmount,
    totalStreetBet: sbAmount,
    potAfter: sbAmount,
    timestamp: Date.now(),
  });

  // Post Big Blind
  const bbPlayer = players[bbSeat];
  const bbAmount = Math.min(bigBlind, bbPlayer.chips);
  bbPlayer.chips -= bbAmount;
  bbPlayer.betThisStreet = bbAmount;
  bbPlayer.totalCommitted = bbAmount;
  if (bbPlayer.chips === 0) bbPlayer.status = 'all_in';
  bbPlayer.lastAction = 'bb';
  bbPlayer.lastActionAmount = bbAmount;
  bbPlayer.lastActionLabel = `大盲 $${bbAmount}`;

  actionHistory.push({
    seq: 2,
    street: 'preflop',
    playerId: bbPlayer.id,
    playerName: bbPlayer.name,
    positionLabel: getPositionLabel(bbSeat, dealerSeat, sbSeat, bbSeat, fundedSeats),
    action: 'bb',
    amount: bbAmount,
    totalStreetBet: bbAmount,
    potAfter: sbAmount + bbAmount,
    timestamp: Date.now(),
  });

  // TDA standard: Preflop currentBet is at least bigBlind (or max posted if short BB? Wait:
  // under TDA Rule 42, if BB posts short all-in, callers still call up to full BB if raising or match max posted?
  // Actually in cash games, if BB only had 40 in a 50/100 game, to call BB's bet is max(sbAmount, bbAmount),
  // while minimum full open-raise is still to 2 * bigBlind (increment = bigBlind)).
  const currentBet = Math.max(sbAmount, bbAmount);
  const lastFullBet = bigBlind;
  const lastFullRaiseIncrement = bigBlind;

  // Preflop first to act:
  // Heads-up -> Dealer (SB) acts first!
  // 3+ players -> UTG (1st active player clockwise left of BB) acts first!
  const firstToAct = isHeadsUp
    ? sbPlayer.status === 'active'
      ? sbSeat
      : null
    : findNextSeat(players, bbSeat, (p) => p.status === 'active');

  const actingSeat = firstToAct === -1 ? null : firstToAct;

  let state: TableEngineState = {
    handNumber,
    street: 'preflop',
    players,
    dealerSeat,
    sbSeat,
    bbSeat,
    actingSeat,
    smallBlind,
    bigBlind,
    deck,
    burnCards: [],
    communityCards: [],
    currentBet,
    lastFullBet,
    lastFullRaiseIncrement,
    fullRaiseSeq: 0,
    lastRiverAggressorSeat: null,
    pots: calculateSidePots(players),
    actionHistory,
    showdown: null,
    isAllInRunout: false,
  };

  // Edge case: both blinds went all-in immediately upon posting blinds
  if (actingSeat === null || countPlayersAbleToAct(state.players) === 0) {
    state.isAllInRunout = true;
    state.actingSeat = null;
  } else if (
    countPlayersAbleToAct(state.players) === 1 &&
    state.players[actingSeat].betThisStreet >= state.currentBet
  ) {
    // e.g. Heads-up where BB posted short all-in <= SB! Refund excess & runout!
    state.isAllInRunout = true;
    state.actingSeat = null;
  }

  return state;
}

function countNonFolded(players: PlayerState[]): number {
  return players.filter((p) => p.status === 'active' || p.status === 'all_in').length;
}

function countPlayersAbleToAct(players: PlayerState[]): number {
  return players.filter((p) => p.status === 'active' && p.chips > 0).length;
}

/**
 * Compute exact legal actions for `seatIndex` under WSOP/TDA rules (including incomplete all-in Rule 47).
 */
export function getLegalActions(
  state: TableEngineState,
  seatIndex: number
): LegalActionBounds {
  const player = state.players[seatIndex];
  if (!player || player.status !== 'active' || state.actingSeat !== seatIndex) {
    return {
      canFold: false,
      canCheck: false,
      canCall: false,
      callAmount: 0,
      canRaise: false,
      minRaiseTo: 0,
      maxRaiseTo: 0,
      minRaiseIncrement: state.lastFullRaiseIncrement,
      canAllIn: false,
      allInTo: 0,
    };
  }

  const toCall = Math.max(0, state.currentBet - player.betThisStreet);
  const canCheck = toCall === 0;
  const canFold = true;
  const callAmount = Math.min(toCall, player.chips);
  const canCall = toCall > 0;

  const maxTotalBet = player.betThisStreet + player.chips;
  // TDA Rule 47: Player only has raise privilege if they have NOT already acted at the current fullRaiseSeq!
  const hasRaisePrivilege = player.lastActedFullRaiseSeq < state.fullRaiseSeq;

  // Also check if at least one other non-folded player has stack above currentBet (otherwise excess is uncallable)
  const opponentCanContestHigherBet = state.players.some(
    (other) =>
      other.seatIndex !== seatIndex &&
      (other.status === 'active' || other.status === 'all_in') &&
      other.betThisStreet + other.chips > state.currentBet
  );

  const canPutMoreThanCurrentBet =
    hasRaisePrivilege && opponentCanContestHigherBet && maxTotalBet > state.currentBet;

  // Minimum full raise total:
  // If preflop and currentBet < bigBlind (short BB edge case), min full open raise is 2 * bigBlind;
  // otherwise currentBet + lastFullRaiseIncrement (or bigBlind if currentBet === 0 postflop).
  const baseBet =
    state.street === 'preflop'
      ? Math.max(state.currentBet, state.bigBlind)
      : state.currentBet;
  const minFullRaiseTo =
    state.currentBet === 0
      ? state.bigBlind
      : baseBet + state.lastFullRaiseIncrement;

  const canMakeFullRaise = canPutMoreThanCurrentBet && maxTotalBet >= minFullRaiseTo;
  const canAllIn =
    player.chips > 0 &&
    (canPutMoreThanCurrentBet || (toCall > 0 && player.chips <= toCall));

  return {
    canFold,
    canCheck,
    canCall,
    callAmount,
    canRaise: canMakeFullRaise,
    minRaiseTo: canMakeFullRaise ? minFullRaiseTo : maxTotalBet,
    maxRaiseTo: canMakeFullRaise ? maxTotalBet : 0,
    minRaiseIncrement: state.lastFullRaiseIncrement,
    canAllIn,
    allInTo: canPutMoreThanCurrentBet ? maxTotalBet : player.betThisStreet + callAmount,
  };
}

/**
 * Check if the current street's betting round is finished.
 */
function isBettingRoundComplete(state: TableEngineState): boolean {
  if (countNonFolded(state.players) <= 1) return true;

  const activePlayers = state.players.filter((p) => p.status === 'active' && p.chips > 0);
  if (activePlayers.length === 0) return true;

  // If every active player has acted on this street AND matched currentBet, round is complete!
  const allMatchedAndActed = activePlayers.every(
    (p) => p.lastActedFullRaiseSeq !== -1 && p.betThisStreet === state.currentBet
  );
  if (allMatchedAndActed) return true;

  // Edge case: only 1 active player left with chips, everyone else is folded or all-in,
  // AND that 1 active player already covers or equals currentBet!
  if (activePlayers.length === 1 && activePlayers[0].betThisStreet >= state.currentBet) {
    // Wait: what if BB in preflop faces SB's limp? If SB is NOT all-in, activePlayers.length === 2.
    // If SB went all-in for <= BB, activePlayers is [BB] and BB's betThisStreet (100) >= currentBet (80),
    // nobody else has chips left, so BB cannot raise anyone — betting is indeed over!
    return true;
  }

  return false;
}

/**
 * Sanitize & validate any requested action (from Human UI or DeepSeek LLM) so an invalid action can NEVER corrupt state.
 */
export function sanitizeAction(
  state: TableEngineState,
  seatIndex: number,
  requestedAction: PlayerActionType,
  requestedTotalOrAmount?: number
): { action: PlayerActionType; targetStreetBet: number } {
  const player = state.players[seatIndex];
  const legal = getLegalActions(state, seatIndex);

  if (requestedAction === 'fold') {
    // Never let an AI accidentally fold when checking is free! (Humans can still fold if they click fold, though check is strictly better)
    if (!player.isHuman && legal.canCheck) {
      return { action: 'check', targetStreetBet: player.betThisStreet };
    }
    return { action: 'fold', targetStreetBet: player.betThisStreet };
  }

  if (requestedAction === 'check') {
    if (legal.canCheck) {
      return { action: 'check', targetStreetBet: player.betThisStreet };
    }
    if (legal.canCall) {
      return {
        action: player.chips <= legal.callAmount ? 'all_in' : 'call',
        targetStreetBet: player.betThisStreet + legal.callAmount,
      };
    }
    return { action: 'fold', targetStreetBet: player.betThisStreet };
  }

  if (requestedAction === 'call') {
    if (legal.canCheck) {
      return { action: 'check', targetStreetBet: player.betThisStreet };
    }
    const target = player.betThisStreet + legal.callAmount;
    return {
      action: legal.callAmount >= player.chips ? 'all_in' : 'call',
      targetStreetBet: target,
    };
  }

  if (requestedAction === 'all_in') {
    if (legal.canAllIn) {
      return { action: 'all_in', targetStreetBet: legal.allInTo };
    }
    if (legal.canCall) {
      return {
        action: legal.callAmount >= player.chips ? 'all_in' : 'call',
        targetStreetBet: player.betThisStreet + legal.callAmount,
      };
    }
    if (legal.canCheck) {
      return { action: 'check', targetStreetBet: player.betThisStreet };
    }
    return { action: 'fold', targetStreetBet: player.betThisStreet };
  }

  // requestedAction === 'raise'
  if (legal.canRaise) {
    const raw = Math.round(requestedTotalOrAmount ?? legal.minRaiseTo);
    const clamped = Math.max(legal.minRaiseTo, Math.min(legal.maxRaiseTo, raw));
    if (clamped >= player.betThisStreet + player.chips) {
      return { action: 'all_in', targetStreetBet: legal.maxRaiseTo };
    }
    return { action: 'raise', targetStreetBet: clamped };
  }

  // Cannot make a full raise, check if player meant short all-in raise
  if (legal.canAllIn && legal.allInTo > state.currentBet) {
    return { action: 'all_in', targetStreetBet: legal.allInTo };
  }

  // Raising was locked (e.g., incomplete all-in Rule 47), fallback smoothly to call or check
  if (legal.canCall) {
    return {
      action: legal.callAmount >= player.chips ? 'all_in' : 'call',
      targetStreetBet: player.betThisStreet + legal.callAmount,
    };
  }
  return { action: 'check', targetStreetBet: player.betThisStreet };
}

/**
 * Apply a player action and transition street / runout / showdown as needed.
 * Note: when a street betting round finishes and more cards need to be dealt (or all-in runout starts),
 * `advanceToNextStreet` can be called either immediately or after chip-gather animation!
 * Here `applyPlayerAction` updates the current street state; if the round ended, `actingSeat` becomes `null`
 * so the UI/3D controller can play chip-gather & card-deal animations cleanly!
 */
export function applyPlayerAction(
  prevState: TableEngineState,
  seatIndex: number,
  rawAction: PlayerActionType,
  rawTargetStreetBet?: number,
  tableTalk?: string
): TableEngineState {
  if (prevState.actingSeat !== seatIndex) {
    return prevState;
  }

  const { action, targetStreetBet } = sanitizeAction(
    prevState,
    seatIndex,
    rawAction,
    rawTargetStreetBet
  );

  const players = prevState.players.map((p) => ({ ...p, isThinking: false }));
  const player = players[seatIndex];
  const fundedSeats = players
    .filter((p) => p.status !== 'out' || p.totalCommitted > 0)
    .map((p) => p.seatIndex);

  let currentBet = prevState.currentBet;
  let lastFullBet = prevState.lastFullBet;
  let lastFullRaiseIncrement = prevState.lastFullRaiseIncrement;
  let fullRaiseSeq = prevState.fullRaiseSeq;
  let lastRiverAggressorSeat = prevState.lastRiverAggressorSeat;

  let chipDelta = 0;

  if (action === 'fold') {
    player.status = 'folded';
    player.lastActedFullRaiseSeq = fullRaiseSeq;
    player.lastAction = 'fold';
    player.lastActionAmount = 0;
    player.lastActionLabel = '弃牌';
  } else if (action === 'check') {
    player.lastActedFullRaiseSeq = fullRaiseSeq;
    player.lastAction = 'check';
    player.lastActionAmount = 0;
    player.lastActionLabel = '过牌';
  } else {
    // call, raise, or all_in
    chipDelta = Math.min(player.chips, Math.max(0, targetStreetBet - player.betThisStreet));
    const newStreetBet = player.betThisStreet + chipDelta;
    player.chips -= chipDelta;
    player.betThisStreet = newStreetBet;
    player.totalCommitted += chipDelta;

    const isNowAllIn = player.chips === 0;
    if (isNowAllIn) {
      player.status = 'all_in';
    }

    if (newStreetBet > currentBet) {
      // Aggressive wager (Bet / Raise / Aggressive All-in)
      const prevBet = currentBet;
      currentBet = newStreetBet;

      // TDA Rule 47 check: does newStreetBet exceed lastFullBet by at least lastFullRaiseIncrement?
      const incrementFromLastFull = newStreetBet - lastFullBet;
      const singleStepIncrement = newStreetBet - prevBet;

      if (prevBet === 0 && newStreetBet >= prevState.bigBlind) {
        // Postflop opening full bet
        fullRaiseSeq += 1;
        lastFullBet = newStreetBet;
        lastFullRaiseIncrement = newStreetBet;
      } else if (incrementFromLastFull >= lastFullRaiseIncrement) {
        // Full legal raise (or cumulative short all-ins reaching full raise threshold)
        fullRaiseSeq += 1;
        lastFullRaiseIncrement = Math.max(lastFullRaiseIncrement, singleStepIncrement);
        lastFullBet = newStreetBet;
      }
      // Note: If incrementFromLastFull < lastFullRaiseIncrement, it is an incomplete all-in:
      // currentBet rises to newStreetBet, but fullRaiseSeq and lastFullRaiseIncrement DO NOT change!

      if (prevState.street === 'river') {
        lastRiverAggressorSeat = seatIndex;
      }

      player.lastActedFullRaiseSeq = fullRaiseSeq;
      player.lastAction = isNowAllIn ? 'all_in' : 'raise';
      player.lastActionAmount = newStreetBet;
      player.lastActionLabel = isNowAllIn
        ? `全下 $${newStreetBet}`
        : prevBet === 0
          ? `下注 $${newStreetBet}`
          : `加注至 $${newStreetBet}`;
    } else {
      // Calling (matching currentBet or calling all-in for less)
      player.lastActedFullRaiseSeq = fullRaiseSeq;
      player.lastAction = isNowAllIn ? 'all_in' : 'call';
      player.lastActionAmount = chipDelta;
      player.lastActionLabel = isNowAllIn ? `全下跟注 $${player.betThisStreet}` : `跟注 $${chipDelta}`;
    }
  }

  if (tableTalk && tableTalk.trim().length > 0) {
    player.tableTalk = tableTalk.trim();
    player.tableTalkAt = Date.now();
  }

  const actionHistory: HandActionRecord[] = [
    ...prevState.actionHistory,
    {
      seq: prevState.actionHistory.length + 1,
      street: prevState.street,
      playerId: player.id,
      playerName: player.name,
      positionLabel: getPositionLabel(
        seatIndex,
        prevState.dealerSeat,
        prevState.sbSeat,
        prevState.bbSeat,
        fundedSeats
      ),
      action,
      amount: chipDelta,
      totalStreetBet: player.betThisStreet,
      potAfter: getTotalPot(players),
      timestamp: Date.now(),
    },
  ];

  const nextState: TableEngineState = {
    ...prevState,
    players,
    currentBet,
    lastFullBet,
    lastFullRaiseIncrement,
    fullRaiseSeq,
    lastRiverAggressorSeat,
    pots: calculateSidePots(players),
    actionHistory,
    actingSeat: null,
  };

  if (isBettingRoundComplete(nextState)) {
    // Refund any uncalled bet immediately when betting round finishes
    const refunded = refundUncalledExcess(nextState.players);
    nextState.players = refunded.players;
    nextState.pots = calculateSidePots(nextState.players);
    nextState.actingSeat = null;

    if (countNonFolded(nextState.players) <= 1) {
      // Everyone else folded -> Uncontested win immediately!
      return resolveUncontested(nextState);
    }

    if (countPlayersAbleToAct(nextState.players) <= 1 && nextState.street !== 'river') {
      // All-in runout! Flip remaining players' cards face-up!
      nextState.isAllInRunout = true;
      nextState.players = nextState.players.map((p) =>
        p.status === 'active' || p.status === 'all_in' ? { ...p, cardsRevealed: true } : p
      );
    }

    return nextState;
  }

  // Otherwise advance clockwise to next active player who needs to act
  const nextSeat = findNextSeat(nextState.players, seatIndex, (p) => {
    if (p.status !== 'active' || p.chips <= 0) return false;
    return p.lastActedFullRaiseSeq === -1 || p.betThisStreet < nextState.currentBet;
  });

  nextState.actingSeat = nextSeat === -1 ? null : nextSeat;
  return nextState;
}

/**
 * Resolve uncontested pot when all opponents folded (no further cards dealt, winner keeps hole cards hidden).
 */
export function resolveUncontested(state: TableEngineState): TableEngineState {
  const winner = state.players.find((p) => p.status !== 'folded' && p.status !== 'out')!;
  const totalPot = getTotalPot(state.players);

  const nextPlayers = state.players.map((p) => ({
    ...p,
    betThisStreet: 0,
    chips: p.id === winner.id ? p.chips + totalPot : p.chips,
  }));

  const summary: ShowdownSummary = {
    handNumber: state.handNumber,
    uncontested: true,
    revealOrderPlayerIds: [],
    revealedPlayerIds: [],
    evaluatedHands: {},
    awards: [
      {
        potLabel: '底池',
        amount: totalPot,
        winners: [
          {
            playerId: winner.id,
            playerName: winner.name,
            share: totalPot,
            oddChipBonus: false,
          },
        ],
      },
    ],
    headlineZh: `${winner.name} 迫使全场弃牌，直接收下底池 $${totalPot.toLocaleString()}`,
  };

  return {
    ...state,
    street: 'showdown',
    players: nextPlayers,
    actingSeat: null,
    showdown: summary,
    isAllInRunout: false,
  };
}

/**
 * Advance from completed street to next street (Burn 1 card + deal Flop/Turn/River, or proceed to Showdown).
 */
export function advanceStreetOrShowdown(prevState: TableEngineState): TableEngineState {
  if (prevState.street === 'showdown') return prevState;

  if (countNonFolded(prevState.players) <= 1) {
    return resolveUncontested(prevState);
  }

  if (prevState.street === 'river') {
    return resolveShowdown(prevState);
  }

  const deck = [...prevState.deck];
  const burnCards = [...prevState.burnCards];
  const communityCards = [...prevState.communityCards];

  let nextStreet: Street = 'flop';
  if (prevState.street === 'preflop') {
    nextStreet = 'flop';
    // Burn 1 card, deal 3 Flop cards
    burnCards.push(deck.shift()!);
    communityCards.push(deck.shift()!, deck.shift()!, deck.shift()!);
  } else if (prevState.street === 'flop') {
    nextStreet = 'turn';
    // Burn 1 card, deal 1 Turn card
    burnCards.push(deck.shift()!);
    communityCards.push(deck.shift()!);
  } else if (prevState.street === 'turn') {
    nextStreet = 'river';
    // Burn 1 card, deal 1 River card
    burnCards.push(deck.shift()!);
    communityCards.push(deck.shift()!);
  }

  const isRunout = countPlayersAbleToAct(prevState.players) <= 1;

  const players = prevState.players.map((p) => ({
    ...p,
    betThisStreet: 0,
    lastActedFullRaiseSeq: -1,
    lastAction: p.status === 'folded' || p.status === 'all_in' ? p.lastAction : undefined,
    lastActionAmount:
      p.status === 'folded' || p.status === 'all_in' ? p.lastActionAmount : undefined,
    lastActionLabel:
      p.status === 'folded' || p.status === 'all_in' ? p.lastActionLabel : undefined,
    cardsRevealed:
      isRunout && (p.status === 'active' || p.status === 'all_in') ? true : p.cardsRevealed,
  }));

  // Post-flop first to act: ALWAYS first active player with chips clockwise left of Dealer Button!
  // (Notice: in Heads-Up, Dealer is SB, so 1st left of Dealer is BB — matching WSOP Heads-Up Post-Flop rule!)
  const firstPostFlop = isRunout
    ? -1
    : findNextSeat(players, prevState.dealerSeat, (p) => p.status === 'active' && p.chips > 0);

  return {
    ...prevState,
    street: nextStreet,
    players,
    deck,
    burnCards,
    communityCards,
    currentBet: 0,
    lastFullBet: 0,
    lastFullRaiseIncrement: prevState.bigBlind,
    fullRaiseSeq: 0,
    actingSeat: firstPostFlop === -1 ? null : firstPostFlop,
    pots: calculateSidePots(players),
    isAllInRunout: isRunout,
  };
}

/**
 * Resolve full WSOP Showdown:
 * - WSOP Showdown Reveal Order (River aggressor first; if checked around / no river action, 1st left of Dealer clockwise)
 * - Exact 7-card best-5 evaluation
 * - Main pot + Multi-way Side pots distribution
 * - Odd chip awarded to first tied winner clockwise left of Dealer Button
 */
export function resolveShowdown(prevState: TableEngineState): TableEngineState {
  const refunded = refundUncalledExcess(prevState.players);
  const players = refunded.players.map((p) => ({ ...p, betThisStreet: 0 }));
  const pots = calculateSidePots(players);

  const contenders = players.filter((p) => p.status === 'active' || p.status === 'all_in');

  // WSOP Showdown Reveal Order (Rule V.5)
  let startRevealSeat: number;
  if (
    prevState.lastRiverAggressorSeat !== null &&
    players[prevState.lastRiverAggressorSeat] &&
    players[prevState.lastRiverAggressorSeat].status !== 'folded'
  ) {
    startRevealSeat = prevState.lastRiverAggressorSeat;
  } else {
    startRevealSeat = findNextSeat(
      players,
      prevState.dealerSeat,
      (p) => p.status === 'active' || p.status === 'all_in'
    );
  }

  const revealOrderPlayerIds: string[] = [];
  const n = players.length;
  for (let offset = 0; offset < n; offset++) {
    const idx = (startRevealSeat + offset) % n;
    const p = players[idx];
    if (p.status === 'active' || p.status === 'all_in') {
      revealOrderPlayerIds.push(p.id);
    }
  }

  // Evaluate 7-card hands
  const evaluatedHands: Record<string, EvaluatedHand> = {};
  for (const c of contenders) {
    evaluatedHands[c.id] = evaluateBestHand([...c.holeCards, ...prevState.communityCards]);
  }

  // Award each pot slice (Main Pot, Side Pot 1, Side Pot 2, ...)
  const awards: PotAward[] = [];
  const winTotalsByPlayer = new Map<string, number>();

  for (const pot of pots) {
    const eligibleContenders = contenders.filter((c) => pot.eligiblePlayerIds.includes(c.id));
    if (eligibleContenders.length === 0) continue;

    // Find best hand among eligible contenders
    let bestEval: EvaluatedHand | null = null;
    let tiedWinners: PlayerState[] = [];

    for (const contender of eligibleContenders) {
      const ev = evaluatedHands[contender.id];
      if (!bestEval) {
        bestEval = ev;
        tiedWinners = [contender];
      } else {
        const cmp = compareEvaluatedHands(ev, bestEval);
        if (cmp > 0) {
          bestEval = ev;
          tiedWinners = [contender];
        } else if (cmp === 0) {
          tiedWinners.push(contender);
        }
      }
    }

    // Sort tied winners in clockwise order starting strictly left of Dealer Button for Odd Chip allocation!
    const sortedTied = [...tiedWinners].sort((a, b) => {
      const distA = (a.seatIndex - prevState.dealerSeat - 1 + n) % n;
      const distB = (b.seatIndex - prevState.dealerSeat - 1 + n) % n;
      return distA - distB;
    });

    const baseShare = Math.floor(pot.amount / sortedTied.length);
    const remainderOddChips = pot.amount % sortedTied.length;

    const potWinners = sortedTied.map((w, idx) => {
      const oddBonus = idx < remainderOddChips ? 1 : 0;
      const share = baseShare + oddBonus;
      winTotalsByPlayer.set(w.id, (winTotalsByPlayer.get(w.id) ?? 0) + share);
      return {
        playerId: w.id,
        playerName: w.name,
        share,
        oddChipBonus: oddBonus > 0,
        handNameZh: evaluatedHands[w.id]?.summaryZh,
      };
    });

    awards.push({
      potLabel: pot.label,
      amount: pot.amount,
      winners: potWinners,
    });
  }

  const finalPlayers = players.map((p) => {
    const won = winTotalsByPlayer.get(p.id) ?? 0;
    const isContender = p.status === 'active' || p.status === 'all_in';
    return {
      ...p,
      chips: p.chips + won,
      cardsRevealed: isContender ? true : p.cardsRevealed,
    };
  });

  // Build headline summary
  const mainAward = awards[0];
  let headlineZh = '摊牌结算完成';
  if (mainAward) {
    if (mainAward.winners.length === 1) {
      const w = mainAward.winners[0];
      const totalWon = winTotalsByPlayer.get(w.playerId) ?? w.share;
      headlineZh = `${w.playerName} 以【${w.handNameZh}】赢下 $${totalWon.toLocaleString()}`;
    } else {
      const names = mainAward.winners.map((w) => w.playerName).join('、');
      headlineZh = `${names} 同为【${mainAward.winners[0].handNameZh}】平分主池`;
    }
  }

  return {
    ...prevState,
    street: 'showdown',
    players: finalPlayers,
    pots,
    actingSeat: null,
    isAllInRunout: false,
    showdown: {
      handNumber: prevState.handNumber,
      uncontested: false,
      revealOrderPlayerIds,
      revealedPlayerIds: prevState.isAllInRunout ? [...revealOrderPlayerIds] : [],
      evaluatedHands,
      awards,
      headlineZh,
    },
  };
}
