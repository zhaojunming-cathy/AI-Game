import { Card, EvaluatedHand, HandCategory, Rank, Suit } from './types';

const RANK_LABELS: Record<Rank, string> = {
  2: '2',
  3: '3',
  4: '4',
  5: '5',
  6: '6',
  7: '7',
  8: '8',
  9: '9',
  10: '10',
  11: 'J',
  12: 'Q',
  13: 'K',
  14: 'A',
};

const RANK_SHORT: Record<Rank, string> = {
  2: '2',
  3: '3',
  4: '4',
  5: '5',
  6: '6',
  7: '7',
  8: '8',
  9: '9',
  10: 'T',
  11: 'J',
  12: 'Q',
  13: 'K',
  14: 'A',
};

const SUIT_SYMBOLS: Record<Suit, string> = {
  spades: '♠',
  hearts: '♥',
  diamonds: '♦',
  clubs: '♣',
};

const SUIT_SHORT: Record<Suit, string> = {
  spades: 's',
  hearts: 'h',
  diamonds: 'd',
  clubs: 'c',
};

export const CATEGORY_NAMES: Record<HandCategory, { zh: string; en: string }> = {
  10: { zh: '皇家同花顺', en: 'Royal Flush' },
  9: { zh: '同花顺', en: 'Straight Flush' },
  8: { zh: '四条', en: 'Four of a Kind' },
  7: { zh: '葫芦', en: 'Full House' },
  6: { zh: '同花', en: 'Flush' },
  5: { zh: '顺子', en: 'Straight' },
  4: { zh: '三条', en: 'Three of a Kind' },
  3: { zh: '两对', en: 'Two Pair' },
  2: { zh: '一对', en: 'One Pair' },
  1: { zh: '高牌', en: 'High Card' },
};

export function createCard(rank: Rank, suit: Suit): Card {
  return {
    id: `${RANK_SHORT[rank]}${SUIT_SHORT[suit]}`,
    suit,
    rank,
    rankLabel: RANK_LABELS[rank],
    suitSymbol: SUIT_SYMBOLS[suit],
  };
}

export function createDeck(): Card[] {
  const suits: Suit[] = ['spades', 'hearts', 'diamonds', 'clubs'];
  const ranks: Rank[] = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14];
  const deck: Card[] = [];
  for (const suit of suits) {
    for (const rank of ranks) {
      deck.push(createCard(rank, suit));
    }
  }
  return deck;
}

export function shuffleDeck(cards: Card[]): Card[] {
  const arr = [...cards];
  const randBuf = new Uint32Array(arr.length);
  if (typeof crypto !== 'undefined' && crypto.getRandomValues) {
    crypto.getRandomValues(randBuf);
    for (let i = arr.length - 1; i > 0; i--) {
      const j = randBuf[i] % (i + 1);
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
  } else {
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
  }
  return arr;
}

/**
 * Compare two EvaluatedHands according to WSOP rules (suits never break ties).
 * Returns > 0 if a > b, < 0 if a < b, 0 if exact tie.
 */
export function compareEvaluatedHands(a: EvaluatedHand, b: EvaluatedHand): number {
  if (a.category !== b.category) {
    return a.category - b.category;
  }
  const len = Math.max(a.tiebreakers.length, b.tiebreakers.length);
  for (let i = 0; i < len; i++) {
    const va = a.tiebreakers[i] ?? 0;
    const vb = b.tiebreakers[i] ?? 0;
    if (va !== vb) return va - vb;
  }
  return 0;
}

/**
 * Evaluate exact 5-card poker hand.
 */
export function evaluateFiveCards(five: Card[]): EvaluatedHand {
  const sorted = [...five].sort((a, b) => b.rank - a.rank);
  const isFlush = sorted.every((c) => c.suit === sorted[0].suit);

  const ranks = sorted.map((c) => c.rank);
  // Check straight (including A-2-3-4-5 wheel)
  let isStraight = false;
  let straightHigh = 0;
  let orderedBestFive = sorted;

  const uniqueRanks = Array.from(new Set(ranks));
  if (uniqueRanks.length === 5) {
    if (ranks[0] - ranks[4] === 4) {
      isStraight = true;
      straightHigh = ranks[0];
    } else if (
      ranks[0] === 14 &&
      ranks[1] === 5 &&
      ranks[2] === 4 &&
      ranks[3] === 3 &&
      ranks[4] === 2
    ) {
      isStraight = true;
      straightHigh = 5; // 5-high straight (Wheel A-2-3-4-5)
      orderedBestFive = [sorted[1], sorted[2], sorted[3], sorted[4], sorted[0]];
    }
  }

  if (isFlush && isStraight) {
    if (straightHigh === 14) {
      return {
        category: 10,
        nameZh: CATEGORY_NAMES[10].zh,
        nameEn: CATEGORY_NAMES[10].en,
        tiebreakers: [14],
        bestFive: orderedBestFive,
        summaryZh: '皇家同花顺 (A-K-Q-J-10)',
      };
    }
    return {
      category: 9,
      nameZh: CATEGORY_NAMES[9].zh,
      nameEn: CATEGORY_NAMES[9].en,
      tiebreakers: [straightHigh],
      bestFive: orderedBestFive,
      summaryZh: `同花顺 (${RANK_LABELS[straightHigh as Rank]} 高)`,
    };
  }

  // Group counts by rank
  const countMap = new Map<Rank, Card[]>();
  for (const c of sorted) {
    const list = countMap.get(c.rank) ?? [];
    list.push(c);
    countMap.set(c.rank, list);
  }

  // Sort groups by (count DESC, rank DESC)
  const groups = Array.from(countMap.entries()).sort((a, b) => {
    if (b[1].length !== a[1].length) return b[1].length - a[1].length;
    return b[0] - a[0];
  });

  const groupSizes = groups.map((g) => g[1].length);
  const groupedCards = groups.flatMap((g) => g[1]);
  const groupRanks = groups.map((g) => g[0]);

  if (groupSizes[0] === 4) {
    return {
      category: 8,
      nameZh: CATEGORY_NAMES[8].zh,
      nameEn: CATEGORY_NAMES[8].en,
      tiebreakers: [groupRanks[0], groupRanks[1]],
      bestFive: groupedCards,
      summaryZh: `四条 ${RANK_LABELS[groupRanks[0]]}`,
    };
  }

  if (groupSizes[0] === 3 && groupSizes[1] === 2) {
    return {
      category: 7,
      nameZh: CATEGORY_NAMES[7].zh,
      nameEn: CATEGORY_NAMES[7].en,
      tiebreakers: [groupRanks[0], groupRanks[1]],
      bestFive: groupedCards,
      summaryZh: `葫芦 (${RANK_LABELS[groupRanks[0]]} 带 ${RANK_LABELS[groupRanks[1]]})`,
    };
  }

  if (isFlush) {
    return {
      category: 6,
      nameZh: CATEGORY_NAMES[6].zh,
      nameEn: CATEGORY_NAMES[6].en,
      tiebreakers: ranks,
      bestFive: sorted,
      summaryZh: `同花 (${RANK_LABELS[ranks[0]]} 高)`,
    };
  }

  if (isStraight) {
    return {
      category: 5,
      nameZh: CATEGORY_NAMES[5].zh,
      nameEn: CATEGORY_NAMES[5].en,
      tiebreakers: [straightHigh],
      bestFive: orderedBestFive,
      summaryZh: `顺子 (${RANK_LABELS[straightHigh as Rank]} 高)`,
    };
  }

  if (groupSizes[0] === 3) {
    return {
      category: 4,
      nameZh: CATEGORY_NAMES[4].zh,
      nameEn: CATEGORY_NAMES[4].en,
      tiebreakers: [groupRanks[0], groupRanks[1], groupRanks[2]],
      bestFive: groupedCards,
      summaryZh: `三条 ${RANK_LABELS[groupRanks[0]]}`,
    };
  }

  if (groupSizes[0] === 2 && groupSizes[1] === 2) {
    return {
      category: 3,
      nameZh: CATEGORY_NAMES[3].zh,
      nameEn: CATEGORY_NAMES[3].en,
      tiebreakers: [groupRanks[0], groupRanks[1], groupRanks[2]],
      bestFive: groupedCards,
      summaryZh: `两对 (${RANK_LABELS[groupRanks[0]]} 与 ${RANK_LABELS[groupRanks[1]]})`,
    };
  }

  if (groupSizes[0] === 2) {
    return {
      category: 2,
      nameZh: CATEGORY_NAMES[2].zh,
      nameEn: CATEGORY_NAMES[2].en,
      tiebreakers: [groupRanks[0], groupRanks[1], groupRanks[2], groupRanks[3]],
      bestFive: groupedCards,
      summaryZh: `一对 ${RANK_LABELS[groupRanks[0]]}`,
    };
  }

  return {
    category: 1,
    nameZh: CATEGORY_NAMES[1].zh,
    nameEn: CATEGORY_NAMES[1].en,
    tiebreakers: ranks,
    bestFive: sorted,
    summaryZh: `高牌 ${RANK_LABELS[ranks[0]]}`,
  };
}

/**
 * Evaluate 5 to 7 cards and return the strongest 5-card combination (C(7,5)=21 combinations).
 * Also supports 2-card preflop quick hint for HUD preview.
 */
export function evaluateBestHand(cards: Card[]): EvaluatedHand {
  if (cards.length < 5) {
    // Preflop 2-card preview helper
    const sorted = [...cards].sort((a, b) => b.rank - a.rank);
    if (sorted.length === 2 && sorted[0].rank === sorted[1].rank) {
      return {
        category: 2,
        nameZh: '口袋对子',
        nameEn: 'Pocket Pair',
        tiebreakers: [sorted[0].rank],
        bestFive: sorted,
        summaryZh: `口袋对 ${sorted[0].rankLabel}${sorted[1].rankLabel}`,
      };
    }
    const suited = sorted.length === 2 && sorted[0].suit === sorted[1].suit;
    return {
      category: 1,
      nameZh: suited ? '同花起手牌' : '高牌起手',
      nameEn: 'High Card',
      tiebreakers: sorted.map((c) => c.rank),
      bestFive: sorted,
      summaryZh:
        sorted.length === 2
          ? `${sorted[0].rankLabel}${sorted[1].rankLabel}${suited ? ' 同花' : ''}`
          : '等待发牌',
    };
  }

  const n = cards.length;
  let best: EvaluatedHand | null = null;

  for (let a = 0; a < n - 4; a++) {
    for (let b = a + 1; b < n - 3; b++) {
      for (let c = b + 1; c < n - 2; c++) {
        for (let d = c + 1; d < n - 1; d++) {
          for (let e = d + 1; e < n; e++) {
            const candidate = evaluateFiveCards([
              cards[a],
              cards[b],
              cards[c],
              cards[d],
              cards[e],
            ]);
            if (!best || compareEvaluatedHands(candidate, best) > 0) {
              best = candidate;
            }
          }
        }
      }
    }
  }

  return best!;
}
