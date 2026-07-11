import type {
  AnalyzeRequest,
  AnalyzeResponse,
  DeckTrackRequest,
  DeckTrackResponse,
  LearningStatsResponse,
  OpponentStatsResponse,
  SimulateSnapshot,
  SimulateStartRequest,
  SimulateStartResponse,
} from '../types';

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

function detailToMessage(detail: unknown): string {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d) => (typeof d === 'object' && d && 'msg' in d ? String((d as { msg: unknown }).msg) : String(d)))
      .join('; ');
  }
  return 'Request failed';
}

async function post<TReq, TRes>(path: string, body: TReq): Promise<TRes> {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let message = res.statusText;
    try {
      const data = await res.json();
      message = detailToMessage(data.detail);
    } catch {
      // response body wasn't JSON; fall back to statusText
    }
    throw new ApiError(res.status, message);
  }
  return (await res.json()) as TRes;
}

async function get<TRes>(path: string): Promise<TRes> {
  const res = await fetch(path);
  if (!res.ok) {
    let message = res.statusText;
    try {
      const data = await res.json();
      message = detailToMessage(data.detail);
    } catch {
      // response body wasn't JSON; fall back to statusText
    }
    throw new ApiError(res.status, message);
  }
  return (await res.json()) as TRes;
}

export const api = {
  analyze: (req: AnalyzeRequest) => post<AnalyzeRequest, AnalyzeResponse>('/api/analyze', req),
  trackDeck: (req: DeckTrackRequest) =>
    post<DeckTrackRequest, DeckTrackResponse>('/api/deck/track', req),
  startSimulation: (req: SimulateStartRequest) =>
    post<SimulateStartRequest, SimulateStartResponse>('/api/simulate/start', req),
  stopSimulation: (run_id: string) => post<{ run_id: string }, { status: string }>('/api/simulate/stop', { run_id }),
  simulationSnapshot: (runId: string) => get<SimulateSnapshot>(`/api/simulate/${runId}`),
  learningStats: () => get<LearningStatsResponse>('/api/stats/learning'),
  opponentStats: () => get<OpponentStatsResponse>('/api/stats/opponents'),
};
