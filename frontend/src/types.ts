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
