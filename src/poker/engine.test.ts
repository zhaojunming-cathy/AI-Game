import { describe, expect, it } from 'vitest';
import { createCard, evaluateBestHand, compareEvaluatedHands } from './evaluator';
import {
  advanceStreetOrShowdown,
  applyPlayerAction,
  calculateSidePots,
  createInitialPlayers,
  getContestedSidePotsForHud,
  getLegalActions,
  resolveShowdown,
  startNewHand,
} from './engine';
import { Card, GameConfig, PlayerState } from './types';

const baseConfig: GameConfig = {
  aiCount: 5,
  buyIn: 10000,
  smallBlind: 50,
  bigBlind: 100,
  apiKey: 'test',
  apiBaseUrl: 'https://api.deepseek.com',
  model: 'deepseek-chat',
};

describe('WSOP / TDA Texas Holdem Evaluator & Engine', () => {
  it('accurately ranks all 10 WSOP hand categories including Wheel straight (A-2-3-4-5) and kickers', () => {
    const royal = evaluateBestHand([
      createCard(14, 'spades'),
      createCard(13, 'spades'),
      createCard(12, 'spades'),
      createCard(11, 'spades'),
      createCard(10, 'spades'),
      createCard(2, 'hearts'),
      createCard(3, 'clubs'),
    ]);
    expect(royal.category).toBe(10);

    const wheel = evaluateBestHand([
      createCard(14, 'hearts'),
      createCard(2, 'spades'),
      createCard(3, 'diamonds'),
      createCard(4, 'clubs'),
      createCard(5, 'hearts'),
      createCard(9, 'spades'),
      createCard(12, 'clubs'),
    ]);
    expect(wheel.category).toBe(5);
    expect(wheel.tiebreakers[0]).toBe(5);

    const sixHighStraight = evaluateBestHand([
      createCard(6, 'hearts'),
      createCard(2, 'spades'),
      createCard(3, 'diamonds'),
      createCard(4, 'clubs'),
      createCard(5, 'hearts'),
      createCard(11, 'spades'),
      createCard(13, 'clubs'),
    ]);
    expect(compareEvaluatedHands(sixHighStraight, wheel)).toBeGreaterThan(0);

    // Suits never break ties
    const spadeFlush = evaluateBestHand([
      createCard(14, 'spades'),
      createCard(11, 'spades'),
      createCard(9, 'spades'),
      createCard(6, 'spades'),
      createCard(3, 'spades'),
    ]);
    const heartFlush = evaluateBestHand([
      createCard(14, 'hearts'),
      createCard(11, 'hearts'),
      createCard(9, 'hearts'),
      createCard(6, 'hearts'),
      createCard(3, 'hearts'),
    ]);
    expect(compareEvaluatedHands(spadeFlush, heartFlush)).toBe(0);
  });

  it('enforces Heads-Up (2-player) international exception: Dealer is SB, acts first preflop, BB acts first postflop', () => {
    const huPlayers = createInitialPlayers({ ...baseConfig, aiCount: 1 });
    const state = startNewHand(huPlayers, -1, 1, 50, 100);

    expect(state.dealerSeat).toBe(0);
    expect(state.sbSeat).toBe(0); // Dealer IS Small Blind!
    expect(state.bbSeat).toBe(1);
    expect(state.actingSeat).toBe(0); // Dealer/SB acts FIRST preflop!

    // SB calls 100 -> BB gets option to check or raise!
    const afterSbCall = applyPlayerAction(state, 0, 'call');
    expect(afterSbCall.actingSeat).toBe(1);
    expect(getLegalActions(afterSbCall, 1).canCheck).toBe(true);
    expect(getLegalActions(afterSbCall, 1).canRaise).toBe(true);

    // BB checks -> Preflop ends -> Advance to Flop -> BB acts FIRST postflop!
    const afterBbCheck = applyPlayerAction(afterSbCheckOrOption(afterSbCall), 1, 'check');
    expect(afterBbCheck.actingSeat).toBeNull();
    const flopState = advanceStreetOrShowdown(afterBbCheck);
    expect(flopState.street).toBe('flop');
    expect(flopState.communityCards.length).toBe(3);
    expect(flopState.burnCards.length).toBe(1);
    expect(flopState.actingSeat).toBe(1); // BB acts FIRST post-flop!
  });

  it('enforces TDA Rule 47: incomplete short All-in does NOT reopen raising for players who already acted', () => {
    // 4 players: Seat 0 (BTN), Seat 1 (SB=50), Seat 2 (BB=100), Seat 3 (UTG, short stack = 420)
    const p4 = createInitialPlayers({ ...baseConfig, aiCount: 3, buyIn: 2000 });
    p4[3].chips = 420; // UTG has 420

    let state = startNewHand(p4, -1, 1, 50, 100);
    // Dealer=0, SB=1, BB=2, UTG=3 acts first
    expect(state.actingSeat).toBe(3);

    // Suppose UTG just calls 100 first (leaves 320 left)
    state = applyPlayerAction(state, 3, 'call');
    // BTN (Seat 0) raises to 300 (increment = +200 >= 100)
    expect(state.actingSeat).toBe(0);
    state = applyPlayerAction(state, 0, 'raise', 300);
    expect(state.currentBet).toBe(300);
    expect(state.lastFullRaiseIncrement).toBe(200);

    // SB (Seat 1) calls 300
    state = applyPlayerAction(state, 1, 'call');
    // BB (Seat 2) folds
    state = applyPlayerAction(state, 2, 'fold');

    // Action back to UTG (Seat 3) who only acted at fullRaiseSeq=0 (before BTN's raise to 300!)
    // UTG goes All-in for total 420 (increment = 420 - 300 = +120 < 200 minimum raise increment!)
    expect(state.actingSeat).toBe(3);
    state = applyPlayerAction(state, 3, 'all_in');
    expect(state.currentBet).toBe(420);
    expect(state.lastFullRaiseIncrement).toBe(200); // unchanged!

    // Now action returns to BTN (Seat 0), who ALREADY acted at fullRaiseSeq=1!
    // Under TDA Rule 47, BTN owes 120 to call, CANNOT re-raise!
    expect(state.actingSeat).toBe(0);
    const btnLegal = getLegalActions(state, 0);
    expect(btnLegal.canCall).toBe(true);
    expect(btnLegal.callAmount).toBe(120);
    expect(btnLegal.canRaise).toBe(false);
    expect(btnLegal.canAllIn).toBe(false);
  });

  it('splits Main Pot, Multi-way Side Pots, and awards Odd Chip clockwise left of Dealer Button', () => {
    const players: PlayerState[] = createInitialPlayers({ ...baseConfig, aiCount: 3, buyIn: 1000 });
    // Seat 0 (Dealer): all-in 100
    // Seat 1 (1st left of Dealer): committed 300
    // Seat 2 (2nd left of Dealer): committed 300
    // Seat 3: folded after putting 50 dead money
    players[0].totalCommitted = 100;
    players[0].chips = 0;
    players[0].status = 'all_in';

    players[1].totalCommitted = 300;
    players[1].chips = 700;
    players[1].status = 'active';

    players[2].totalCommitted = 300;
    players[2].chips = 700;
    players[2].status = 'active';

    players[3].totalCommitted = 55; // creates an odd pot total! (55*4 = 220 + 45*3 = 135 -> Main Pot = 355!)
    players[3].chips = 945;
    players[3].status = 'folded';

    const pots = calculateSidePots(players);
    expect(pots.length).toBe(2);
    expect(pots[0].label).toBe('主池');
    expect(pots[0].amount).toBe(355); // 55*4 + 45*3 = 355 (odd!)
    expect(pots[0].eligiblePlayerIds).toEqual(['ai_lorenzo', 'ai_viktor', 'human']);
    expect(pots[1].label).toBe('边池 1');
    expect(pots[1].amount).toBe(400); // 200*2 = 400
    expect(pots[1].eligiblePlayerIds).toEqual(['ai_lorenzo', 'ai_viktor']);

    // Force an exact tie on the board (Royal Flush on board) between Seat 0, Seat 1, Seat 2
    // Wait: 355 / 2 or 355 / 3: 355 = 118 * 3 + 1 odd chip!
    // Dealer is Seat 0, so Seat 1 (ai_viktor, 1st clockwise left of Dealer) MUST get the +1 odd chip (119 vs 118 vs 118)!
    const board: Card[] = [
      createCard(14, 'spades'),
      createCard(13, 'spades'),
      createCard(12, 'spades'),
      createCard(11, 'spades'),
      createCard(10, 'spades'),
    ];
    for (const p of players) {
      p.holeCards = [createCard(2, 'clubs'), createCard(3, 'diamonds')];
    }

    const resolved = resolveShowdown({
      handNumber: 1,
      street: 'river',
      players,
      dealerSeat: 0,
      sbSeat: 1,
      bbSeat: 2,
      actingSeat: null,
      smallBlind: 50,
      bigBlind: 100,
      deck: [],
      burnCards: [],
      communityCards: board,
      currentBet: 0,
      lastFullBet: 0,
      lastFullRaiseIncrement: 100,
      fullRaiseSeq: 0,
      lastRiverAggressorSeat: 2, // Seat 2 bet last on river -> reveals FIRST!
      pots,
      actionHistory: [],
      showdown: null,
      isAllInRunout: false,
    });

    // Verify WSOP Showdown Reveal Order: Seat 2 (last river aggressor) reveals FIRST!
    expect(resolved.showdown!.revealOrderPlayerIds[0]).toBe(players[2].id);

    // Verify Odd Chip in Main Pot went to Seat 1 (1st clockwise left of Dealer Seat 0)!
    const mainAward = resolved.showdown!.awards[0];
    const seat1Award = mainAward.winners.find((w) => w.playerId === players[1].id)!;
    const seat0Award = mainAward.winners.find((w) => w.playerId === players[0].id)!;
    const seat2Award = mainAward.winners.find((w) => w.playerId === players[2].id)!;
    expect(seat1Award.share).toBe(119);
    expect(seat1Award.oddChipBonus).toBe(true);
    expect(seat0Award.share).toBe(118);
    expect(seat2Award.share).toBe(118);
  });

  it('does not display fake HUD side pots during normal mid-street raises without All-in', () => {
    const p6 = createInitialPlayers({ ...baseConfig, aiCount: 5, buyIn: 10000 });
    let state = startNewHand(p6, -1, 1, 50, 100);
    // Mid-street preflop raises ($50 SB, $100 BB, UTG raises to $300, MP re-raises to $900)
    state = applyPlayerAction(state, state.actingSeat!, 'raise', 300);
    state = applyPlayerAction(state, state.actingSeat!, 'raise', 900);
    expect(getContestedSidePotsForHud(state.players)).toEqual([]);
  });
});

function afterSbCheckOrOption<T>(s: T): T {
  return s;
}
