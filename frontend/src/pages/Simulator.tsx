import { useEffect, useMemo, useState } from 'react';
import { api, ApiError } from '../api/client';
import { useSimulationSocket } from '../api/useSimulationSocket';
import type { AgentTypeId } from '../types';

const PANEL = 'rounded-xl border border-white/10 bg-black/20 p-4';

const AGENT_OPTIONS: { id: AgentTypeId; label: string }[] = [
  { id: 'random', label: 'Random' },
  { id: 'tight_passive', label: 'Tight Passive' },
  { id: 'loose_aggressive', label: 'Loose Aggressive' },
  { id: 'calling_station', label: 'Calling Station' },
];

// Maps the backend Agent.name (e.g. "TightPassive") to the same display label used in the config form.
const AGENT_LABEL: Record<string, string> = {
  Random: 'Random',
  TightPassive: 'Tight Passive',
  LooseAggressive: 'Loose Aggressive',
  CallingStation: 'Calling Station',
};

const DEFAULT_ROTATION: AgentTypeId[] = ['random', 'tight_passive', 'loose_aggressive', 'calling_station'];

const HAND_COUNT_OPTIONS = [200, 1000, 5000, 20000, 100000];

function seatFill(n: number): AgentTypeId[] {
  return Array.from({ length: n }, (_, i) => DEFAULT_ROTATION[i % DEFAULT_ROTATION.length]);
}

export function Simulator() {
  const [nPlayers, setNPlayers] = useState(4);
  const [agentTypes, setAgentTypes] = useState<AgentTypeId[]>(seatFill(4));
  const [nHands, setNHands] = useState(5000);
  const [runId, setRunId] = useState<string | null>(null);
  const [targetHands, setTargetHands] = useState(0);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const { snapshot, error: wsError, connected } = useSimulationSocket(runId);

  useEffect(() => {
    setAgentTypes((prev) => {
      if (prev.length === nPlayers) return prev;
      const next = seatFill(nPlayers);
      for (let i = 0; i < Math.min(prev.length, nPlayers); i++) next[i] = prev[i];
      return next;
    });
  }, [nPlayers]);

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
      const res = await api.startSimulation({ n_players: nPlayers, agent_types: agentTypes, n_hands: nHands });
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
              Rule-based agents play full NLHE hands against each other headlessly; watch the dashboard update live.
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
        <section className="space-y-4">
          {!runId && (
            <div className={`${PANEL} text-center text-sm text-neutral-500`}>
              Configure the table and press Start Simulation to see live stats.
            </div>
          )}

          {runId && (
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
                    Speed:{' '}
                    <span className="font-medium text-white">{(snapshot?.hands_per_sec ?? 0).toFixed(0)} h/s</span>
                  </span>
                </div>
              </div>

              <div className={PANEL}>
                <div className="h-2 w-full overflow-hidden rounded-full bg-black/30">
                  <div
                    className="h-full rounded-full bg-amber-500 transition-[width]"
                    style={{ width: `${progressPct}%` }}
                  />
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
          )}
        </section>
      </div>
    </div>
  );
}
