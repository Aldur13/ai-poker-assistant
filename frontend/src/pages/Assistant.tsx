import { useEffect, useMemo, useState } from 'react';
import { api, ApiError } from '../api/client';
import { CardPicker } from '../components/CardPicker';
import { EquityBar } from '../components/EquityBar';
import { EvTable } from '../components/EvTable';
import { ExplanationPanel } from '../components/ExplanationPanel';
import { PokerCard } from '../components/PokerCard';
import { RecommendationPanel } from '../components/RecommendationPanel';
import { ACTION_HISTORY_OPTIONS, OPPONENT_STYLES, positionLabel } from '../lib/poker';
import type { AnalyzeRequest, AnalyzeResponse } from '../types';

type Slot = string | null;
type PickerTarget = { kind: 'hole'; index: 0 | 1 } | { kind: 'flop'; index: 0 | 1 | 2 } | { kind: 'turn' } | { kind: 'river' };

const PANEL = 'rounded-xl border border-white/10 bg-black/20 p-4';

export function Assistant() {
  const [nPlayers, setNPlayers] = useState(6);
  const [position, setPosition] = useState<number>(0);
  const [pot, setPot] = useState(100);
  const [toCall, setToCall] = useState(0);
  const [stack, setStack] = useState<string>('');
  const [oppStyle, setOppStyle] = useState<string>('Unknown');
  const [foldToRaise, setFoldToRaise] = useState<string>('');
  const [actionHistory, setActionHistory] = useState<string[]>([]);
  const [iterations, setIterations] = useState(5000);

  const [hole, setHole] = useState<[Slot, Slot]>([null, null]);
  const [flop, setFlop] = useState<[Slot, Slot, Slot]>([null, null, null]);
  const [turn, setTurn] = useState<Slot>(null);
  const [river, setRiver] = useState<Slot>(null);

  const [pickerTarget, setPickerTarget] = useState<PickerTarget | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);

  useEffect(() => {
    if (position >= nPlayers) setPosition(0);
  }, [nPlayers, position]);

  const usedCards = useMemo(() => {
    const set = new Set<string>();
    for (const c of [...hole, ...flop, turn, river]) {
      if (c && c === excludedCard()) continue;
      if (c) set.add(c);
    }
    return set;

    function excludedCard(): string | null {
      if (!pickerTarget) return null;
      if (pickerTarget.kind === 'hole') return hole[pickerTarget.index];
      if (pickerTarget.kind === 'flop') return flop[pickerTarget.index];
      if (pickerTarget.kind === 'turn') return turn;
      return river;
    }
  }, [hole, flop, turn, river, pickerTarget]);

  const boardArray = useMemo(() => {
    if (flop.some((c) => c === null)) return [];
    const arr = [...flop] as string[];
    if (turn) arr.push(turn);
    if (river) arr.push(river);
    return arr;
  }, [flop, turn, river]);

  const canAnalyze = hole[0] !== null && hole[1] !== null && pot >= 0 && !loading;

  function handleSelect(card: string) {
    if (!pickerTarget) return;
    if (pickerTarget.kind === 'hole') {
      setHole((h) => {
        const next = [...h] as [Slot, Slot];
        next[pickerTarget.index] = card;
        return next;
      });
    } else if (pickerTarget.kind === 'flop') {
      setFlop((f) => {
        const next = [...f] as [Slot, Slot, Slot];
        next[pickerTarget.index] = card;
        return next;
      });
    } else if (pickerTarget.kind === 'turn') {
      setTurn(card);
    } else {
      setRiver(card);
    }
  }

  function clearHole() {
    setHole([null, null]);
  }
  function clearBoard() {
    setFlop([null, null, null]);
    setTurn(null);
    setRiver(null);
  }
  function clearTurnRiver() {
    setTurn(null);
    setRiver(null);
  }

  function toggleActionHistory(tag: string) {
    setActionHistory((prev) => (prev.includes(tag) ? prev.filter((t) => t !== tag) : [...prev, tag]));
  }

  async function handleAnalyze() {
    setError(null);
    setLoading(true);
    try {
      const req: AnalyzeRequest = {
        hole_cards: hole as string[],
        board: boardArray,
        n_players: nPlayers,
        position,
        pot,
        to_call: toCall,
        iterations,
      };
      if (stack !== '' && !Number.isNaN(Number(stack))) {
        req.stacks = Array(nPlayers).fill(Number(stack));
      }
      if (actionHistory.length > 0) req.action_history = actionHistory;
      if (oppStyle !== 'Unknown' || foldToRaise !== '') {
        req.opponent_profile = {
          style_label: oppStyle !== 'Unknown' ? oppStyle.toLowerCase() : undefined,
          fold_to_raise: foldToRaise !== '' ? Number(foldToRaise) / 100 : undefined,
        };
      }
      const res = await api.analyze(req);
      setResult(res);
    } catch (e) {
      setResult(null);
      setError(e instanceof ApiError ? e.message : 'Unexpected error contacting the server.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-6">
      <div className="grid gap-6 lg:grid-cols-[380px_1fr]">
        {/* --- Input column --- */}
        <section className={`${PANEL} space-y-5`}>
          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs text-neutral-400">
              Players
              <input
                type="number"
                min={2}
                max={9}
                value={nPlayers}
                onChange={(e) => setNPlayers(Math.min(9, Math.max(2, Number(e.target.value) || 2)))}
                className="mt-1 w-full rounded-md border border-white/10 bg-black/30 px-2 py-1.5 text-white"
              />
            </label>
            <label className="text-xs text-neutral-400">
              Position
              <select
                value={position}
                onChange={(e) => setPosition(Number(e.target.value))}
                className="mt-1 w-full rounded-md border border-white/10 bg-black/30 px-2 py-1.5 text-white"
              >
                {Array.from({ length: nPlayers }, (_, i) => i).map((i) => (
                  <option key={i} value={i}>
                    {positionLabel(i, nPlayers)}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-xs text-neutral-400">
              Pot
              <input
                type="number"
                min={0}
                value={pot}
                onChange={(e) => setPot(Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-md border border-white/10 bg-black/30 px-2 py-1.5 text-white"
              />
            </label>
            <label className="text-xs text-neutral-400">
              To Call
              <input
                type="number"
                min={0}
                value={toCall}
                onChange={(e) => setToCall(Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-md border border-white/10 bg-black/30 px-2 py-1.5 text-white"
              />
            </label>
            <label className="text-xs text-neutral-400">
              Stack (optional)
              <input
                type="number"
                min={0}
                value={stack}
                onChange={(e) => setStack(e.target.value)}
                placeholder="all seats"
                className="mt-1 w-full rounded-md border border-white/10 bg-black/30 px-2 py-1.5 text-white placeholder:text-neutral-600"
              />
            </label>
            <label className="text-xs text-neutral-400">
              Iterations
              <select
                value={iterations}
                onChange={(e) => setIterations(Number(e.target.value))}
                className="mt-1 w-full rounded-md border border-white/10 bg-black/30 px-2 py-1.5 text-white"
              >
                {[1000, 5000, 20000, 50000].map((n) => (
                  <option key={n} value={n}>
                    {n.toLocaleString()}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <label className="text-xs text-neutral-400">
              Opponent style
              <select
                value={oppStyle}
                onChange={(e) => setOppStyle(e.target.value)}
                className="mt-1 w-full rounded-md border border-white/10 bg-black/30 px-2 py-1.5 text-white"
              >
                {OPPONENT_STYLES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-xs text-neutral-400">
              Fold-to-raise % (optional)
              <input
                type="number"
                min={0}
                max={100}
                value={foldToRaise}
                onChange={(e) => setFoldToRaise(e.target.value)}
                placeholder="40"
                className="mt-1 w-full rounded-md border border-white/10 bg-black/30 px-2 py-1.5 text-white placeholder:text-neutral-600"
              />
            </label>
          </div>

          <div>
            <div className="mb-1.5 text-xs text-neutral-400">Action history</div>
            <div className="flex flex-wrap gap-1.5">
              {ACTION_HISTORY_OPTIONS.map((tag) => (
                <button
                  key={tag}
                  type="button"
                  onClick={() => toggleActionHistory(tag)}
                  className={`rounded-full border px-2.5 py-1 text-xs transition ${
                    actionHistory.includes(tag)
                      ? 'border-amber-400 bg-amber-500/20 text-amber-300'
                      : 'border-white/10 bg-black/20 text-neutral-400 hover:border-white/30'
                  }`}
                >
                  {tag}
                </button>
              ))}
            </div>
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <span className="text-xs text-neutral-400">Hole cards</span>
              <button type="button" onClick={clearHole} className="text-[11px] text-neutral-500 hover:text-neutral-300">
                clear
              </button>
            </div>
            <div className="flex gap-2">
              <PokerCard card={hole[0]} label="Hole 1" onClick={() => setPickerTarget({ kind: 'hole', index: 0 })} />
              <PokerCard card={hole[1]} label="Hole 2" onClick={() => setPickerTarget({ kind: 'hole', index: 1 })} />
            </div>
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <span className="text-xs text-neutral-400">Flop</span>
              <button type="button" onClick={clearBoard} className="text-[11px] text-neutral-500 hover:text-neutral-300">
                clear board
              </button>
            </div>
            <div className="flex gap-2">
              {flop.map((c, i) => (
                <PokerCard
                  key={i}
                  card={c}
                  label={`Flop ${i + 1}`}
                  onClick={() => setPickerTarget({ kind: 'flop', index: i as 0 | 1 | 2 })}
                />
              ))}
            </div>
          </div>

          <div className="flex gap-4">
            <div>
              <div className="mb-1.5 text-xs text-neutral-400">Turn</div>
              <PokerCard
                card={turn}
                label="Turn"
                disabled={flop.some((c) => c === null)}
                onClick={() => setPickerTarget({ kind: 'turn' })}
              />
            </div>
            <div>
              <div className="mb-1.5 text-xs text-neutral-400">River</div>
              <PokerCard card={river} label="River" disabled={!turn} onClick={() => setPickerTarget({ kind: 'river' })} />
            </div>
            {(turn || river) && (
              <button
                type="button"
                onClick={clearTurnRiver}
                className="mt-6 h-fit text-[11px] text-neutral-500 hover:text-neutral-300"
              >
                clear turn/river
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={handleAnalyze}
            disabled={!canAnalyze}
            className="w-full rounded-lg bg-amber-500 py-2.5 font-semibold text-black transition hover:bg-amber-400 disabled:cursor-not-allowed disabled:bg-neutral-700 disabled:text-neutral-400"
          >
            {loading ? 'Analyzing…' : 'Analyze'}
          </button>
        </section>

        {/* --- Results column --- */}
        {/* min-w-0: prevents this grid item's default min-width:auto from letting any wide
            nested content stretch the whole page horizontally on narrow viewports. */}
        <section className="min-w-0 space-y-4">
          {error && (
            <div className="rounded-lg border border-red-500/40 bg-red-950/40 px-4 py-3 text-sm text-red-300">
              {error}
            </div>
          )}

          {!result && !loading && (
            <div className={`${PANEL} text-center text-sm text-neutral-500`}>
              Fill in hole cards and press Analyze to get a recommendation.
            </div>
          )}

          {result && (
            <>
              <RecommendationPanel recommendation={result.recommendation} confidence={result.confidence} />

              <div className="grid gap-4 sm:grid-cols-2">
                <div className={PANEL}>
                  <EquityBar
                    win={result.win_pct}
                    tie={result.tie_pct}
                    loss={result.loss_pct}
                    equity={result.equity_pct}
                  />
                </div>
                <div className={PANEL}>
                  <EvTable ev={result.ev_by_action} best={result.recommendation} />
                </div>
              </div>

              <div className={`${PANEL} flex flex-wrap justify-between gap-3 text-sm text-neutral-300`}>
                <span>
                  Hand: <span className="font-medium text-white">{result.hand_strength}</span>
                </span>
                <span>
                  Outs: <span className="font-medium text-white">{result.outs}</span>
                </span>
                {result.pot_odds != null && (
                  <span>
                    Pot odds: <span className="font-medium text-white">{(result.pot_odds * 100).toFixed(1)}%</span>
                  </span>
                )}
              </div>

              {result.draws.length > 0 && (
                <div className={PANEL}>
                  <div className="mb-2 text-xs tracking-wide text-neutral-400 uppercase">Draws</div>
                  <ul className="space-y-1 text-sm text-neutral-300">
                    {result.draws.map((d) => (
                      <li key={d.name} className="flex justify-between">
                        <span>{d.name}</span>
                        <span className="text-neutral-400">
                          {d.outs} outs ({(d.improve_probability * 100).toFixed(1)}%)
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className={PANEL}>
                <div className="mb-2 text-xs tracking-wide text-neutral-400 uppercase">Explanation</div>
                <ExplanationPanel lines={result.explanation} />
              </div>
            </>
          )}
        </section>
      </div>

      {pickerTarget && (
        <CardPicker
          usedCards={usedCards}
          onSelect={handleSelect}
          onClose={() => setPickerTarget(null)}
          title={
            pickerTarget.kind === 'hole'
              ? `Hole card ${pickerTarget.index + 1}`
              : pickerTarget.kind === 'flop'
                ? `Flop card ${pickerTarget.index + 1}`
                : pickerTarget.kind === 'turn'
                  ? 'Turn card'
                  : 'River card'
          }
        />
      )}
    </div>
  );
}
