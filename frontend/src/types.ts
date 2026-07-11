// Mirrors backend/app/schemas.py — keep in sync when the Pydantic models change.

export interface OpponentProfile {
  style_label?: string | null;
  vpip?: number | null;
  pfr?: number | null;
  fold_to_raise?: number | null;
}

export interface AnalyzeRequest {
  hole_cards: string[];
  board: string[];
  n_players: number;
  position?: number | null;
  stacks?: number[] | null;
  pot: number;
  to_call?: number;
  action_history?: string[] | null;
  opponent_profile?: OpponentProfile | null;
  iterations?: number;
}

export interface DrawOut {
  name: string;
  outs: number;
  improve_probability: number;
}

export interface EvByAction {
  FOLD: number;
  CHECK?: number | null;
  CALL?: number | null;
  RAISE?: number | null;
}

export interface AnalyzeResponse {
  recommendation: 'FOLD' | 'CHECK' | 'CALL' | 'RAISE';
  win_pct: number;
  tie_pct: number;
  loss_pct: number;
  equity_pct: number;
  hand_strength: string;
  outs: number;
  draws: DrawOut[];
  pot_odds?: number | null;
  ev_by_action: EvByAction;
  confidence: number;
  explanation: string[];
}

export interface DeckTrackRequest {
  known_cards: string[];
}

export interface DeckTrackResponse {
  remaining_count: number;
  remaining_cards: string[];
  rank_counts: Record<string, number>;
  suit_counts: Record<string, number>;
  notes: string[];
}

// --- Simulator (Phase 4) ---

export type AgentTypeId = 'random' | 'tight_passive' | 'loose_aggressive' | 'calling_station' | 'learning';

export interface SimulateStartRequest {
  n_players: number;
  agent_types: AgentTypeId[];
  n_hands: number;
  seed?: number;
  learning_enabled?: boolean;
}

export interface SimulateStartResponse {
  run_id: string;
}

export interface AgentStatSnapshot {
  seat: number;
  name: string;
  hands_played: number;
  hands_won: number;
  net_chips: number;
  win_rate: number;
  vpip: number;
}

export interface RecentHandSummary {
  hand_number: number;
  board: string[];
  pot: number;
  winners: Record<string, number>;
}

export interface SimulateSnapshot {
  status: 'running' | 'stopped' | 'done';
  hands_played: number;
  hands_per_sec: number;
  agents: AgentStatSnapshot[];
  recent_hands: RecentHandSummary[];
}

export interface SimulationTick extends SimulateSnapshot {
  type: 'tick';
}

export interface SimulationWsError {
  type: 'error';
  detail: string;
}

export type SimulationWsMessage = SimulationTick | SimulationWsError;

// --- Learning stats (Phase 5) ---

export interface ActionMixEntry {
  visits: number;
  avg_return: number;
}

export interface StateSummary {
  state_key: string;
  description: string;
  total_visits: number;
  actions: Record<string, ActionMixEntry>;
}

export interface LearningCurvePoint {
  hand_number: number;
  avg_return_cumulative: number;
  win_rate_cumulative: number;
  avg_return_window: number;
  win_rate_window: number;
}

export interface LearningStatsResponse {
  states_learned: number;
  top_states: StateSummary[];
  bluff_success_rate: number;
  curve: LearningCurvePoint[];
  net_chips_total: number;
  hands_sampled: number;
}

export interface OpponentProfileSummary {
  name: string;
  hands_played: number;
  vpip: number;
  pfr: number;
  aggression_factor: number;
  fold_to_raise: number;
  style_label: string;
}

export interface OpponentStatsResponse {
  profiles: OpponentProfileSummary[];
}
