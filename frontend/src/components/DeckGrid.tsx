import { RANKS, SUITS, parseCard } from '../lib/cards';

interface DeckGridProps {
  knownCards: Set<string>;
  onToggle: (card: string) => void;
}

/** Full 52-card deck grid: known/marked cards are dimmed and flagged with a checkmark,
 * everything else renders in its normal suit color. Clicking any cell toggles it between
 * known/unknown — this is the visual proof behind POST /api/deck/track's remaining-deck
 * math. Layout mirrors CardPicker's suit-column grid so the two pages feel consistent. */
export function DeckGrid({ knownCards, onToggle }: DeckGridProps) {
  return (
    <div className="grid grid-cols-4 gap-1.5 sm:gap-2">
      {SUITS.map((suit) => (
        <div key={suit.code} className="flex flex-col gap-1.5">
          {RANKS.map((rank) => {
            const card = `${rank}${suit.code}`;
            const known = knownCards.has(card);
            return (
              <button
                key={card}
                type="button"
                onClick={() => onToggle(card)}
                title={known ? `${card} — marked known, click to clear` : `${card} — click to mark known`}
                className={`relative flex items-center justify-center gap-0.5 rounded-md border py-1.5 text-xs font-semibold
                  transition sm:text-sm ${
                    known
                      ? 'border-amber-500/30 bg-neutral-800/70 text-neutral-600'
                      : `border-neutral-300 bg-white hover:-translate-y-0.5 hover:shadow-md ${parseCard(card).suit.colorClass}`
                  }`}
              >
                <span>{rank}</span>
                <span>{suit.symbol}</span>
                {known && (
                  <span className="absolute -top-1.5 -right-1.5 flex h-3.5 w-3.5 items-center justify-center rounded-full bg-amber-500 text-[9px] font-bold text-black">
                    ✓
                  </span>
                )}
              </button>
            );
          })}
        </div>
      ))}
    </div>
  );
}
