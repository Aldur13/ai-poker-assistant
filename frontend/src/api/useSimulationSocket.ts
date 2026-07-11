import { useEffect, useRef, useState } from 'react';
import type { SimulateSnapshot, SimulationWsMessage } from '../types';

interface UseSimulationSocketResult {
  snapshot: SimulateSnapshot | null;
  error: string | null;
  connected: boolean;
}

const MAX_RECONNECT_ATTEMPTS = 5;
const RECONNECT_BASE_DELAY_MS = 500;

/** Streams live progress ticks from /ws/simulation/{runId}; null runId means "not connected".
 * A dropped connection (network blip, server restart) retries with capped exponential
 * backoff up to MAX_RECONNECT_ATTEMPTS before failing gracefully with a clear error message
 * instead of leaving the UI silently stuck mid-run. */
export function useSimulationSocket(runId: string | null): UseSimulationSocketResult {
  const [snapshot, setSnapshot] = useState<SimulateSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [connected, setConnected] = useState(false);
  const attemptRef = useRef(0);

  useEffect(() => {
    setSnapshot(null);
    setError(null);
    setConnected(false);
    attemptRef.current = 0;
    if (!runId) return;

    let ws: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let closedByCleanup = false;
    let done = false;

    function connect() {
      const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
      ws = new WebSocket(`${protocol}://${window.location.host}/ws/simulation/${runId}`);

      ws.onopen = () => {
        attemptRef.current = 0;
        setConnected(true);
        setError(null);
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data as string) as SimulationWsMessage;
          if (msg.type === 'error') {
            setError(msg.detail);
            return;
          }
          setSnapshot(msg);
          if (msg.status === 'done' || msg.status === 'stopped') done = true;
        } catch {
          // ignore malformed frame
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (closedByCleanup || done) return;
        if (attemptRef.current >= MAX_RECONNECT_ATTEMPTS) {
          setError('Lost connection to the simulation feed and could not reconnect.');
          return;
        }
        const delay = RECONNECT_BASE_DELAY_MS * 2 ** attemptRef.current;
        attemptRef.current += 1;
        reconnectTimer = setTimeout(connect, delay);
      };

      ws.onerror = () => {
        // onclose fires right after and drives the retry/fail-gracefully decision.
      };
    }

    connect();

    return () => {
      closedByCleanup = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [runId]);

  return { snapshot, error, connected };
}
