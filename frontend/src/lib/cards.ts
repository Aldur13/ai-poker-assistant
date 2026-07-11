// Card string convention matches the backend: rank char + suit char, e.g. "As", "Td".
export const RANKS = ['A', 'K', 'Q', 'J', 'T', '9', '8', '7', '6', '5', '4', '3', '2'] as const;

export interface SuitInfo {
  code: 's' | 'h' | 'd' | 'c';
  symbol: string;
  colorClass: string;
}

export const SUITS: SuitInfo[] = [
  { code: 's', symbol: '♠', colorClass: 'text-neutral-900' },
  { code: 'h', symbol: '♥', colorClass: 'text-red-600' },
  { code: 'd', symbol: '♦', colorClass: 'text-blue-600' },
  { code: 'c', symbol: '♣', colorClass: 'text-emerald-600' },
];

export const SUIT_BY_CODE: Record<string, SuitInfo> = Object.fromEntries(
  SUITS.map((s) => [s.code, s]),
);

export function allCards(): string[] {
  const cards: string[] = [];
  for (const s of SUITS) {
    for (const r of RANKS) {
      cards.push(`${r}${s.code}`);
    }
  }
  return cards;
}

export function parseCard(card: string): { rank: string; suit: SuitInfo } {
  return { rank: card[0], suit: SUIT_BY_CODE[card[1]] };
}
