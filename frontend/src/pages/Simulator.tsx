import { useEffect, useMemo, useState } from 'react';
import { api, ApiError } from '../api/client';
import { useSimulationSocket } from '../api/useSimulationSocket';
import { LearningChart } from '../components/LearningChart';
import { StatCards } from '../components/StatCards';
import type { AgentTypeId, LearningStatsResponse, OpponentStatsResponse } from '../types';

const PANEL = 'rounded-xl border border-white/10 bg-black/20 p-4';

const AGENT_OPTIONS: { id: AgentTypeId; label: string }[] = [
  { id: 'random', label: 'Random' },
  { id: 'tight_passive', label: 'Tight Passive' },
  { id: 'loose_aggressive', label: 'Loose Aggressive' },
  { id: 'calling_station', label: 'Calling Station' },
  { id: 'learning', label: 'Learning' },
];

// Maps the backend Agent.name (e.g. "TightPassive") to the same display label used in the config form.
const AGENT_LABEL: Record<string, string> = {
  Random: 'Random',
  TightPassive: 'Tight Passive',
  LooseAggressive: 'Loose Aggressive',
  CallingStation: 'Calling Station',
  Learning: 'Learning',
};

const DEFAULT_ROTATION: AgentTypeId[] = ['random', 'tight_passive', 'loose_aggressive', 'calling_station'];

const HAND_COUNT_OPTIONS = [200, 1000, 5000, 20000, 100000];

const LEARNING_STATS_POLL_MS = 3000;

function seatFill(n: number): AgentTypeId[] {
  return Array.from({ length: n }, (_, i) => DEFAULT_ROTATION[i % DEFAULT_ROTATION.length]);
}

function formatPct(x: number): string {
  return `${(x * 100).toFixed(1)}%`;
}

export function Simulator() {
  const [nPlayers, setNPlayers] = useState(4);
  const [agentTypes, setAgentTypes] = useState<AgentTypeId[]>(seatFill(4));
  const [nHands, setNHands] = useState(5000);
  const [learningEnabled, setLearningEnabled] = useState(false);
  const [runId, setRunId] = useState<string | null>(null);
  const [targetHands, setTargetHands] = useState(0);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<'dashboard' | 'learning'>('dashboard');

  const { snapshot, error: wsError, connected } = useSimulationSocket(runId);

  const usesLearningAgent = agentTypes.includes('learning');

  useEffect(() => {
    setAgentTypes((prev) => {
      if (prev.length === nPlayers) return prev;
      const next = seatFill(nPlayers);
      for (let i = 0; i < Math.min(prev.length, nPlayers); i++) next[i] = prev[i];
      return next;
    });
  }, [nPlayers]);

  // A "Learning" seat requires learning_enabled server-side (422 otherwise) — keep the
  // toggle in sync so picking the agent type "just works" instead of surfacing an error.
  useEffect(() => {
    if (usesLearningAgent) setLearningEnabled(true);
  }, [usesLearningAgent]);

  const isRunning = snapshot?.status === 'running' || (runId !== null && snapshot === null);

  const progressPct = useMemo(() => {
    if (!snapshot || targetHands === 0) return 0;
    return Math.min(100, (snapshot.hands_played / targetHands) * 100);
  }, [snapshot, targetHands]);

  function setSeatAgent(seat: number, id: AgentTypeId) {
    setAgentTypes((prev) => prev.map((a, i) => (i === seat ? id : a)));
  }

  async function handleStart() {
    setError(null);
    setStarting(true);
    try {
      const res = await api.startSimulation({
        n_players: nPlayers,
        agent_types: agentTypes,
        n_hands: nHands,
        learning_enabled: learningEnabled,
      });
      setTargetHands(nHands);
      setRunId(res.run_id);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Unexpected error contacting the server.');
    } finally {
      setStarting(false);
    }
  }

  async function handleStop() {
    if (!runId) return;
    try {
      await api.stopSimulation(runId);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Unexpected error contacting the server.');
    }
  }

  const statusLabel = snapshot?.status ?? (runId ? 'connecting…' : 'idle');
  const statusColor =
    statusLabel === 'running' || statusLabel === 'connecting…'
      ? 'text-emerald-400'
      : statusLabel === 'done'
        ? 'text-amber-400'
        : statusLabel === 'stopped'
          ? 'text-red-400'
          : 'text-neutral-500';

  return (
    <div className="mx-auto max-w-6xl px-4 py-6">
      <div className="grid gap-6 lg:grid-cols-[340px_1fr]">
        {/* --- Config column --- */}
        <section className={`${PANEL} space-y-5`}>
          <div>
            <h2 className="text-lg font-semibold text-amber-400">Self-Play Simulator</h2>
            <p className="mt-1 text-xs text-neutral-500">
              Agents play full NLHE hands against each other headlessly; watch the dashboard update live.
            </p>
          </div>

          <label className="block text-xs text-neutral-400">
            Players
            <input
              type="number"
              min={2}
              max={6}
              value={nPlayers}
              disabled={isRunning}
              onChange={(e) => setNPlayers(Math.min(6, Math.max(2, Number(e.target.value) || 2)))}
              className="mt-1 w-full rounded-md border border-white/10 bg-black/30 px-2 py-1.5 text-white disabled:opacity-50"
            />
          </label>

          <div className="space-y-2">
            <div className="text-xs text-neutral-400">Seats</div>
            {agentTypes.map((agent, seat) => (
              <div key={seat} className="flex items-center gap-2">
                <span className="w-14 shrink-0 text-[11px] text-neutral-500">Seat {seat}</span>
                <select
                  value={agent}
                  disabled={isRunning}
                  onChange={(e) => setSeatAgent(seat, e.target.value as AgentTypeId)}
                  className="w-full rounded-md border border-white/10 bg-black/30 px-2 py-1.5 text-sm text-white disabled:opacity-50"
                >
                  {AGENT_OPTIONS.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.label}
                    </option>
                  ))}
                </select>
              </div>
            ))}
          </div>

          <label className="block text-xs text-neutral-400">
            Hands to play
            <select
              value={nHands}
              disabled={isRunning}
              onChange={(e) => setNHands(Number(e.target.value))}
              className="mt-1 w-full rounded-md border border-white/10 bg-black/30 px-2 py-1.5 text-white disabled:opacity-50"
            >
              {HAND_COUNT_OPTIONS.map((n) => (
                <option key={n} value={n}>
                  {n.toLocaleString()}
                </option>
              ))}
            </select>
          </label>

          <label className="flex items-center gap-2 text-xs text-neutral-400">
            <input
              type="checkbox"
              checked={learningEnabled}
              disabled={isRunning || usesLearningAgent}
              onChange={(e) => setLearningEnabled(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-white/20 bg-black/30 accent-amber-500"
            />
            Enable learning (trains &amp; persists to poker.db)
            {usesLearningAgent && <span className="text-neutral-600">— required for a Learning seat</span>}
          </label>

          {!isRunning ? (
            <button
              type="button"
              onClick={handleStart}
              disabled={starting}
              className="w-full rounded-lg bg-amber-500 py-2.5 font-semibold text-black transition hover:bg-amber-400 disabled:cursor-not-allowed disabled:bg-neutral-700 disabled:text-neutral-400"
            >
              {starting ? 'Starting…' : 'Start Simulation'}
            </button>
          ) : (
            <button
              type="button"
              onClick={handleStop}
              className="w-full rounded-lg bg-red-600 py-2.5 font-semibold text-white transition hover:bg-red-500"
            >
              Stop
            </button>
          )}

          {(error || wsError) && (
            <div className="rounded-lg border border-red-500/40 bg-red-950/40 px-3 py-2 text-xs text-red-300">
              {error || wsError}
            </div>
          )}
        </section>

        {/* --- Dashboard column --- */}
        {/* min-w-0 overrides the grid item's default min-width:auto — without it, a wide
            child (the Learning tab's min-w-[560px] tables) forces this whole track to grow,
            which stretches the page horizontally on narrow viewports even though the table's
            own wrapper already scrolls internally via overflow-x-auto. */}
        <section className="min-w-0 space-y-4">
          <div className="flex gap-1 border-b border-white/10">
            {(['dashboard', 'learning'] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTab(t)}
                className={`-mb-px border-b-2 px-3 py-2 text-sm font-medium transition ${
                  tab === t
                    ? 'border-amber-400 text-amber-400'
                    : 'border-transparent text-neutral-500 hover:text-neutral-300'
                }`}
              >
                {t === 'dashboard' ? 'Live Dashboard' : 'Learning'}
              </button>
            ))}
          </div>

          {tab === 'dashboard' ? (
            <DashboardTab
              runId={runId}
              snapshot={snapshot}
              connected={connected}
              statusLabel={statusLabel}
              statusColor={statusColor}
              targetHands={targetHands}
              progressPct={progressPct}
            />
          ) : (
            <LearningTab active={tab === 'learning'} />
          )}
        </section>
      </div>
    </div>
  );
}

function DashboardTab({
  runId,
  snapshot,
  connected,
  statusLabel,
  statusColor,
  targetHands,
  progressPct,
}: {
  runId: string | null;
  snapshot: ReturnType<typeof useSimulationSocket>['snapshot'];
  connected: boolean;
  statusLabel: string;
  statusColor: string;
  targetHands: number;
  progressPct: number;
}) {
  if (!runId) {
    return (
      <div className={`${PANEL} text-center text-sm text-neutral-500`}>
        Configure the table and press Start Simulation to see live stats.
      </div>
    );
  }

  return (
    <>
      <div className={`${PANEL} flex flex-wrap items-center justify-between gap-3`}>
        <div className="flex items-center gap-4">
          <span className={`text-sm font-semibold uppercase tracking-wide ${statusColor}`}>{statusLabel}</span>
          {!connected && statusLabel !== 'done' && statusLabel !== 'stopped' && (
            <span className="text-xs text-neutral-500">connecting to live feed…</span>
          )}
        </div>
        <div className="flex gap-6 text-sm text-neutral-300">
          <span>
            Hands:{' '}
            <span className="font-medium text-white">
              {(snapshot?.hands_played ?? 0).toLocaleString()} / {targetHands.toLocaleString()}
            </span>
          </span>
          <span>
            Speed: <span className="font-medium text-white">{(snapshot?.hands_per_sec ?? 0).toFixed(0)} h/s</span>
          </span>
        </div>
      </div>

      <div className={PANEL}>
        <div className="h-2 w-full overflow-hidden rounded-full bg-black/30">
          <div className="h-full rounded-full bg-amber-500 transition-[width]" style={{ width: `${progressPct}%` }} />
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        {(snapshot?.agents ?? []).map((a) => (
          <div key={a.seat} className={PANEL}>
            <div className="flex items-baseline justify-between">
              <span className="font-medium text-white">
                Seat {a.seat} · {AGENT_LABEL[a.name] ?? a.name}
              </span>
              <span className={`font-mono text-sm ${a.net_chips >= 0 ? 'text-emerald-400' : 'text-red-400'}`}>
                {a.net_chips >= 0 ? '+' : ''}
                {a.net_chips.toLocaleString()}
              </span>
            </div>
            <div className="mt-2 flex justify-between text-xs text-neutral-400">
              <span>Win rate: {(a.win_rate * 100).toFixed(1)}%</span>
              <span>VPIP: {(a.vpip * 100).toFixed(1)}%</span>
              <span>Hands: {a.hands_played.toLocaleString()}</span>
            </div>
          </div>
        ))}
      </div>

      <div className={PANEL}>
        <div className="mb-2 text-xs tracking-wide text-neutral-400 uppercase">Recent Hands</div>
        {(snapshot?.recent_hands.length ?? 0) === 0 ? (
          <div className="text-sm text-neutral-500">No hands completed yet.</div>
        ) : (
          <ul className="space-y-1.5 text-sm text-neutral-300">
            {[...(snapshot?.recent_hands ?? [])].reverse().map((h) => (
              <li key={h.hand_number} className="flex items-center justify-between gap-2 border-b border-white/5 pb-1.5 last:border-0">
                <span className="text-neutral-500">#{h.hand_number}</span>
                <span className="font-mono">{h.board.length > 0 ? h.board.join(' ') : 'no flop'}</span>
                <span>
                  Pot <span className="font-medium text-white">{h.pot}</span>
                </span>
                <span className="text-amber-400">
                  Seat{Object.keys(h.winners).length > 1 ? 's' : ''} {Object.keys(h.winners).join(', ')}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
}

function LearningTab({ active }: { active: boolean }) {
  const [learning, setLearning] = useState<LearningStatsResponse | null>(null);
  const [opponents, setOpponents] = useState<OpponentStatsResponse | null>(null);
  const [fetchError, setFetchError] = useState<string | null>(null);

  useEffect(() => {
    if (!active) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;

    async function poll() {
      try {
        const [l, o] = await Promise.all([api.learningStats(), api.opponentStats()]);
        if (!cancelled) {
          setLearning(l);
          setOpponents(o);
          setFetchError(null);
        }
      } catch (e) {
        if (!cancelled) setFetchError(e instanceof ApiError ? e.message : 'Could not load learning stats.');
      } finally {
        // Self-throttling: schedule the next poll only once this one has resolved, rather
        // than a fixed setInterval — the learning-stats query scans the full decision
        // history and can take longer than the poll period once poker.db accumulates a lot
        // of hands, and a fixed interval would pile up overlapping requests indefinitely.
        if (!cancelled) timer = setTimeout(poll, LEARNING_STATS_POLL_MS);
      }
    }

    poll();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [active]);

  if (fetchError) {
    return (
      <div className="rounded-lg border border-red-500/40 bg-red-950/40 px-3 py-2 text-xs text-red-300">
        {fetchError}
      </div>
    );
  }

  if (!learning) {
    return <div className={`${PANEL} text-center text-sm text-neutral-500`}>Loading learning stats…</div>;
  }

  return (
    <>
      <StatCards
        stats={[
          { label: 'States learned', value: learning.states_learned.toLocaleString() },
          { label: 'Bluff success rate', value: formatPct(learning.bluff_success_rate) },
          {
            label: 'Learning agent net chips',
            value: `${learning.net_chips_total >= 0 ? '+' : ''}${Math.round(learning.net_chips_total).toLocaleString()}`,
            accent: learning.net_chips_total >= 0 ? 'positive' : 'negative',
          },
          { label: 'Hands sampled', value: learning.hands_sampled.toLocaleString() },
        ]}
      />

      <div className={PANEL}>
        <div className="mb-2 text-xs tracking-wide text-neutral-400 uppercase">Learning Curve</div>
        <LearningChart data={learning.curve} />
      </div>

      <div className={PANEL}>
        <div className="mb-2 text-xs tracking-wide text-neutral-400 uppercase">Top Learned States</div>
        {learning.top_states.length === 0 ? (
          <div className="text-sm text-neutral-500">No states learned yet.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-sm">
              <thead>
                <tr className="text-left text-xs tracking-wide text-neutral-400 uppercase">
                  <th className="pb-1.5 font-medium">State</th>
                  <th className="pb-1.5 text-right font-medium">Visits</th>
                  <th className="pb-1.5 text-left font-medium">Action mix (visits, avg return)</th>
                </tr>
              </thead>
              <tbody>
                {learning.top_states.slice(0, 12).map((s) => (
                  <tr key={s.state_key} className="border-t border-white/5 text-neutral-300">
                    <td className="py-1.5 pr-3" title={s.state_key}>
                      {s.description}
                    </td>
                    <td className="py-1.5 text-right font-mono">{s.total_visits}</td>
                    <td className="py-1.5 text-xs">
                      {Object.entries(s.actions)
                        .sort((a, b) => b[1].visits - a[1].visits)
                        .map(([action, mix]) => (
                          <span key={action} className="mr-3 inline-block">
                            <span className="text-neutral-400">{action}</span>{' '}
                            <span className="font-mono">
                              {mix.visits} @ {mix.avg_return >= 0 ? '+' : ''}
                              {mix.avg_return.toFixed(1)}
                            </span>
                          </span>
                        ))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className={PANEL}>
        <div className="mb-2 text-xs tracking-wide text-neutral-400 uppercase">Opponent Profiles</div>
        {(opponents?.profiles.length ?? 0) === 0 ? (
          <div className="text-sm text-neutral-500">No profiles yet.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] text-sm">
              <thead>
                <tr className="text-left text-xs tracking-wide text-neutral-400 uppercase">
                  <th className="pb-1.5 font-medium">Name</th>
                  <th className="pb-1.5 text-right font-medium">Hands</th>
                  <th className="pb-1.5 text-right font-medium">VPIP</th>
                  <th className="pb-1.5 text-right font-medium">PFR</th>
                  <th className="pb-1.5 text-right font-medium">AF</th>
                  <th className="pb-1.5 text-right font-medium">Fold-to-raise</th>
                  <th className="pb-1.5 text-right font-medium">Style</th>
                </tr>
              </thead>
              <tbody>
                {(opponents?.profiles ?? []).map((p) => (
                  <tr key={p.name} className="border-t border-white/5 text-neutral-300">
                    <td className="py-1.5 font-medium text-white">{p.name}</td>
                    <td className="py-1.5 text-right font-mono">{p.hands_played.toLocaleString()}</td>
                    <td className="py-1.5 text-right font-mono">{formatPct(p.vpip)}</td>
                    <td className="py-1.5 text-right font-mono">{formatPct(p.pfr)}</td>
                    <td className="py-1.5 text-right font-mono">{p.aggression_factor.toFixed(2)}</td>
                    <td className="py-1.5 text-right font-mono">{formatPct(p.fold_to_raise)}</td>
                    <td className="py-1.5 text-right text-amber-400">{p.style_label}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
