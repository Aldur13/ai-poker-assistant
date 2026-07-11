interface RecommendationPanelProps {
  recommendation: 'FOLD' | 'CHECK' | 'CALL' | 'RAISE';
  confidence: number; // 0..1
}

const STYLES: Record<RecommendationPanelProps['recommendation'], { bg: string; ring: string }> = {
  FOLD: { bg: 'from-red-600 to-red-800', ring: 'ring-red-400/40' },
  CHECK: { bg: 'from-sky-600 to-sky-800', ring: 'ring-sky-400/40' },
  CALL: { bg: 'from-amber-500 to-amber-700', ring: 'ring-amber-300/40' },
  RAISE: { bg: 'from-emerald-600 to-emerald-800', ring: 'ring-emerald-400/40' },
};

export function RecommendationPanel({ recommendation, confidence }: RecommendationPanelProps) {
  const style = STYLES[recommendation];
  const pct = Math.round(confidence * 100);

  return (
    <div
      className={`rounded-xl bg-gradient-to-br ${style.bg} p-6 text-center shadow-lg ring-2 ${style.ring}`}
    >
      <div className="text-xs font-medium tracking-widest text-white/70 uppercase">
        Recommended action
      </div>
      <div className="mt-1 text-4xl font-black tracking-tight text-white drop-shadow-sm">
        {recommendation}
      </div>
      <div className="mx-auto mt-4 h-2 w-full max-w-xs overflow-hidden rounded-full bg-black/30">
        <div className="h-full rounded-full bg-white/90" style={{ width: `${pct}%` }} />
      </div>
      <div className="mt-1.5 text-sm text-white/80">{pct}% confidence</div>
    </div>
  );
}
