import { RANKS, SUITS, parseCard } from '../lib/cards';

interface CardPickerProps {
  usedCards: Set<string>;
  onSelect: (card: string) => void;
  onClose: () => void;
  title?: string;
}

/** 52-card grid modal. Cards already in play anywhere are greyed out and unclickable —
 * this doubles as visible proof that the deck is tracked consistently across all slots. */
export function CardPicker({ usedCards, onSelect, onClose, title }: CardPickerProps) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-xl border border-amber-500/20 bg-neutral-900 p-4 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-sm font-semibold tracking-wide text-amber-400 uppercase">
            {title ?? 'Pick a card'}
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded px-2 py-1 text-neutral-400 hover:bg-white/10 hover:text-white"
          >
            ✕
          </button>
        </div>
        <div className="grid grid-cols-4 gap-2">
          {SUITS.map((suit) => (
            <div key={suit.code} className="flex flex-col gap-1.5">
              {RANKS.map((rank) => {
                const card = `${rank}${suit.code}`;
                const used = usedCards.has(card);
                return (
                  <button
                    key={card}
                    type="button"
                    disabled={used}
                    onClick={() => {
                      onSelect(card);
                      onClose();
                    }}
                    className={`flex items-center justify-center gap-0.5 rounded-md border py-1 text-sm font-semibold
                      transition ${
                        used
                          ? 'cursor-not-allowed border-neutral-800 bg-neutral-800 text-neutral-600'
                          : `border-neutral-300 bg-white hover:-translate-y-0.5 hover:shadow-md ${parseCard(card).suit.colorClass}`
                      }`}
                  >
                    <span>{rank}</span>
                    <span>{suit.symbol}</span>
                  </button>
                );
              })}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
