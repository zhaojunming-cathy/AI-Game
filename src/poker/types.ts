export type Suit = 'spades' | 'hearts' | 'diamonds' | 'clubs';
export type Rank = 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14;

export interface Card {
  id: string; // e.g., "As", "Td", "7h"
  suit: Suit;
  rank: Rank;
  rankLabel: string; // "2".."10", "J", "Q", "K", "A"
  suitSymbol: string; // "♠", "♥", "♦", "♣"
}

export type HandCategory =
  | 1 // High Card 高牌
  | 2 // One Pair 一对
  | 3 // Two Pair 两对
  | 4 // Three of a Kind 三条
  | 5 // Straight 顺子
  | 6 // Flush 同花
  | 7 // Full House 葫芦
  | 8 // Four of a Kind 四条
  | 9 // Straight Flush 同花顺
  | 10; // Royal Flush 皇家同花顺

export interface EvaluatedHand {
  category: HandCategory;
  nameZh: string;
  nameEn: string;
  tiebreakers: number[]; // Lexicographic score vector after category
  bestFive: Card[];
  summaryZh: string;
}

export type Street = 'idle' | 'preflop' | 'flop' | 'turn' | 'river' | 'showdown';

export type PlayerActionType = 'fold' | 'check' | 'call' | 'raise' | 'all_in';

export interface PersonaAppearance {
  gender: 'male' | 'female';
  skinColor: string;
  hairColor: string;
  hairStyle: 'slicked' | 'wavy' | 'short_parted' | 'updo' | 'silver_swept' | 'bob';
  outfitPrimary: string;
  outfitSecondary: string;
  shirtColor: string;
  accentColor: string; // tie / bowtie / necklace / lapel pin
  accessory: 'glasses_gold' | 'sunglasses' | 'bowtie' | 'necklace_pearl' | 'pocket_square' | 'monocle_none';
  hasBeard?: boolean;
}

export interface AiPersona {
  id: string;
  name: string;
  nameEn: string;
  title: string;
  tag: string;
  styleSummary: string;
  systemPrompt: string;
  aggression: number; // 0..1 for fallback engine
  tightness: number; // 0..1 for fallback engine
  bluffFreq: number; // 0..1 for fallback engine
  appearance: PersonaAppearance;
  sampleTalks: {
    raise: string[];
    allIn: string[];
    call: string[];
    fold: string[];
  };
}

export type PlayerStatus = 'active' | 'folded' | 'all_in' | 'out';

export interface PlayerState {
  id: string;
  seatIndex: number; // 0 is always human FPV seat; 1..N are around the oval table
  totalSeatSlot: number; // mapped physical 0..8 table slot for balanced symmetry
  name: string;
  isHuman: boolean;
  persona?: AiPersona;
  chips: number;
  betThisStreet: number;
  totalCommitted: number;
  holeCards: Card[];
  cardsRevealed: boolean;
  status: PlayerStatus;
  lastActedFullRaiseSeq: number; // -1 if hasn't acted on current street
  lastAction?: PlayerActionType | 'sb' | 'bb';
  lastActionAmount?: number;
  lastActionLabel?: string;
  isThinking: boolean;
  pendingGesture?: PlayerActionType;
  pendingGestureAt?: number;
  tableTalk?: string;
  tableTalkAt?: number;
}

export interface PotSlice {
  id: string;
  label: string; // "主池" | "边池 1" | ...
  amount: number;
  eligiblePlayerIds: string[];
}

export interface HandActionRecord {
  seq: number;
  street: Street;
  playerId: string;
  playerName: string;
  positionLabel: string;
  action: PlayerActionType | 'sb' | 'bb';
  amount: number; // chip delta added on this action
  totalStreetBet: number; // player's street total after action
  potAfter: number;
  timestamp: number;
}

export interface AiThoughtLog {
  id: string;
  handNumber: number;
  street: Street;
  playerId: string;
  playerName: string;
  personaTag: string;
  holeCards: Card[];
  communityCards: Card[];
  action: PlayerActionType;
  amount: number;
  thought: string;
  tableTalk?: string;
  source: 'deepseek' | 'fallback';
  latencyMs: number;
}

export interface PotAward {
  potLabel: string;
  amount: number;
  winners: {
    playerId: string;
    playerName: string;
    share: number;
    oddChipBonus: boolean;
    handNameZh?: string;
  }[];
}

export interface ShowdownSummary {
  handNumber: number;
  uncontested: boolean;
  revealOrderPlayerIds: string[];
  revealedPlayerIds: string[]; // progressively populated during showdown animation
  evaluatedHands: Record<string, EvaluatedHand>;
  awards: PotAward[];
  headlineZh: string;
}

export interface LegalActionBounds {
  canFold: boolean;
  canCheck: boolean;
  canCall: boolean;
  callAmount: number; // exact additional chips needed to call (capped at player.chips)
  canRaise: boolean; // false if incomplete all-in did not reopen action or opponent stacks/own stack insufficient
  minRaiseTo: number; // minimum total street bet if raising
  maxRaiseTo: number; // player.betThisStreet + player.chips
  minRaiseIncrement: number;
  canAllIn: boolean;
  allInTo: number;
}

export interface GameConfig {
  aiCount: number; // 1..8
  buyIn: number;
  smallBlind: number;
  bigBlind: number;
  apiKey: string;
  apiBaseUrl: string;
  model: string;
}
