/** Mirrors the position-classing heuristic in backend/app/api/routes_analyze.py::_position_note. */
export function positionLabel(position: number, nPlayers: number): string {
  if (position === 0) return 'Button';
  if (position === 1) return 'Small Blind';
  if (position === 2) return 'Big Blind';
  const remaining = Math.max(1, nPlayers - 3);
  const idx = position - 3;
  const third = remaining / 3;
  if (idx < third) return 'Early Position';
  if (idx < 2 * third) return 'Middle Position';
  return 'Late Position';
}

export const ACTION_HISTORY_OPTIONS = [
  'Limped',
  'Raised',
  '3-Bet',
  '4-Bet',
  'Check-Raised',
  'Donk Bet',
  'C-Bet',
  'All-In',
] as const;

export const OPPONENT_STYLES = ['Unknown', 'Tight', 'Loose', 'Aggressive', 'Passive'] as const;
