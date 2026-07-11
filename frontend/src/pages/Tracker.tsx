import { useEffect, useMemo, useState } from 'react';
import { api, ApiError } from '../api/client';
import { CardPicker } from '../components/CardPicker';
import { DeckGrid } from '../components/DeckGrid';
import { PokerCard } from '../components/PokerCard';
import { StatCards } from '../components/StatCards';
import { RANKS, SUITS } from '../lib/cards';
import type { DeckTrackResponse } from '../types';

const PANEL = 'rounded-xl border border-white/10 bg-black/20 p-4';
const MAX_KNOWN = 52;

// Suit-symbol colors tuned for standalone use on the dark panel background (as opposed to
// SuitInfo.colorClass, which assumes a white card face behind the glyph).
const DARK_BG_SUIT_COLOR: Record<string, string> = {
  s: 'text-neutral-300',
  h: 'text-red-500',
  d: 'text-blue-400',
  c: 'text-emerald-500',
};

export function Tracker() {
  const [known, setKnown] = useState<string[]>([]);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [result, setResult] = useState<DeckTrackResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const knownSet = useMemo(() => new Set(known), [known]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api
      .trackDeck({ known_cards: known })
      .then((res) => {
        if (!cancelled) {
          setResult(res);
          setError(null);
        }
      })
      .catch((e) => {
        if (!cancelled) setError(e instanceof ApiError ? e.message : 'Unexpected error contacting the server.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [known]);

  function toggleCard(card: string) {
    setKnown((prev) => (prev.includes(card) ? prev.filter((c) => c !== card) : [...prev, card]));
  }

  function addFromPicker(card: string) {
    setKnown((prev) => (prev.includes(card) ? prev : [...prev, card]));
  }

  function clearAll() {
    setKnown([]);
  }

  const rankCounts = result?.rank_counts;
  const suitCounts = result?.suit_counts;
  const remainingCount = result?.remaining_count ?? 52 - known.length;

  return (
    <div className="mx-auto max-w-6xl px-4 py-6">
      <div className="grid gap-6 lg:grid-cols-[380px_1fr]">
        {/* --- Known cards column --- */}
        <section className={`${PANEL} space-y-4`}>
          <div>
            <h2 className="text-lg font-semibold text-amber-400">Card Tracker</h2>
            <p className="mt-1 text-xs text-neutral-500">
              Mark every card you can see — your hole cards, the board, folded hands shown at
              showdown — and watch the remaining-deck composition update live.
            </p>
          </div>

          <div className="flex items-center justify-between">
            <span className="text-xs text-neutral-400">
              Known cards ({known.length}/{MAX_KNOWN})
            </span>
            <div className="flex gap-3">
              <button
                type="button"
                onClick={() => setPickerOpen(true)}
                disabled={known.length >= MAX_KNOWN}
                className="text-[11px] font-medium text-amber-400 hover:text-amber-300 disabled:cursor-not-allowed disabled:text-neutral-600"
              >
                + add card
              </button>
              {known.length > 0 && (
                <button type="button" onClick={clearAll} className="text-[11px] text-neutral-500 hover:text-neutral-300">
                  clear all
                </button>
              )}
            </div>
          </div>

          {known.length === 0 ? (
            <div className="rounded-lg border border-dashed border-white/10 py-6 text-center text-xs text-neutral-500">
              No cards marked yet. Click a card in the deck grid, or "add card", to mark it known.
            </div>
          ) : (
            <div className="flex flex-wrap gap-2">
              {known.map((c) => (
                <PokerCard key={c} card={c} size="sm" onClick={() => toggleCard(c)} />
              ))}
            </div>
          )}

          {error && (
            <div className="rounded-lg border border-red-500/40 bg-red-950/40 px-3 py-2 text-xs text-red-300">{error}</div>
          )}
        </section>

        {/* --- Deck state column --- */}
        {/* min-w-0: prevents this grid item's default min-width:auto from letting any wide
            nested content stretch the whole page horizontally on narrow viewports. */}
        <section className="min-w-0 space-y-4">
          <StatCards
            stats={[
              { label: 'Cards remaining', value: `${remainingCount}/52` },
              { label: 'Cards known', value: String(known.length) },
              { label: 'Remaining %', value: `${((remainingCount / 52) * 100).toFixed(0)}%` },
              { label: 'Status', value: loading ? 'updating…' : 'live', accent: loading ? 'neutral' : 'positive' },
            ]}
          />

          <div className={PANEL}>
            <div className="mb-2 text-xs tracking-wide text-neutral-400 uppercase">Full Deck</div>
            <div className="overflow-x-auto">
              <DeckGrid knownCards={knownSet} onToggle={toggleCard} />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className={PANEL}>
              <div className="mb-2 text-xs tracking-wide text-neutral-400 uppercase">Remaining by Rank</div>
              <div className="space-y-1.5">
                {RANKS.map((r) => {
                  const remaining = rankCounts?.[r] ?? 4;
                  return (
                    <div key={r} className="flex items-center gap-2 text-xs">
                      <span className="w-4 font-mono text-neutral-400">{r}</span>
                      <div className="h-2 flex-1 overflow-hidden rounded-full bg-black/30">
                        <div
                          className="h-full rounded-full bg-amber-500 transition-[width]"
                          style={{ width: `${(remaining / 4) * 100}%` }}
                        />
                      </div>
                      <span className="w-6 text-right font-mono text-neutral-300">{remaining}</span>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className={PANEL}>
              <div className="mb-2 text-xs tracking-wide text-neutral-400 uppercase">Remaining by Suit</div>
              <div className="space-y-2.5">
                {SUITS.map((s) => {
                  const remaining = suitCounts?.[s.code] ?? 13;
                  return (
                    <div key={s.code} className="flex items-center gap-2 text-sm">
                      <span className={`w-5 text-base ${DARK_BG_SUIT_COLOR[s.code]}`}>{s.symbol}</span>
                      <div className="h-2 flex-1 overflow-hidden rounded-full bg-black/30">
                        <div
                          className="h-full rounded-full bg-amber-500 transition-[width]"
                          style={{ width: `${(remaining / 13) * 100}%` }}
                        />
                      </div>
                      <span className="w-6 text-right font-mono text-neutral-300">{remaining}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          <div className={PANEL}>
            <div className="mb-2 text-xs tracking-wide text-neutral-400 uppercase">Combo Notes</div>
            {(result?.notes.length ?? 0) === 0 ? (
              <div className="text-sm text-neutral-500">
                Mark two or more cards of the same rank to see pocket-pair combo odds shift — e.g.
                two visible Kings means only one KK combo remains, 6x less likely than a fresh deck.
              </div>
            ) : (
              <ul className="space-y-1 text-sm text-neutral-300">
                {result?.notes.map((n) => (
                  <li key={n}>{n}</li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </div>

      {pickerOpen && (
        <CardPicker usedCards={knownSet} onSelect={addFromPicker} onClose={() => setPickerOpen(false)} title="Mark a card known" />
      )}
    </div>
  );
}
