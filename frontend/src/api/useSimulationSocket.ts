import { useEffect, useState } from 'react';
import type { SimulateSnapshot, SimulationWsMessage } from '../types';

interface UseSimulationSocketResult {
  snapshot: SimulateSnapshot | null;
  error: string | null;
  connected: boolean;
}

/** Streams live progress ticks from /ws/simulation/{runId}; null runId means "not connected". */
export function useSimulationSocket(runId: string | null): UseSimulationSocketResult {
  const [snapshot, setSnapshot] = useState<SimulateSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    setSnapshot(null);
    setError(null);
    setConnected(false);
    if (!runId) return;

    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${protocol}://${window.location.host}/ws/simulation/${runId}`);

    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onerror = () => setError('WebSocket connection error.');
    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data as string) as SimulationWsMessage;
        if (msg.type === 'error') {
          setError(msg.detail);
          return;
        }
        setSnapshot(msg);
      } catch {
        // ignore malformed frame
      }
    };

    return () => ws.close();
  }, [runId]);

  return { snapshot, error, connected };
}
