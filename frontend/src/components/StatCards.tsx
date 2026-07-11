interface Stat {
  label: string;
  value: string;
  accent?: 'positive' | 'negative' | 'neutral';
}

interface StatCardsProps {
  stats: Stat[];
}

const ACCENT_CLASS: Record<NonNullable<Stat['accent']>, string> = {
  positive: 'text-emerald-400',
  negative: 'text-red-400',
  neutral: 'text-amber-400',
};

export function StatCards({ stats }: StatCardsProps) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {stats.map((s) => (
        <div key={s.label} className="rounded-xl border border-white/10 bg-black/20 p-3">
          <div className="text-[11px] tracking-wide text-neutral-500 uppercase">{s.label}</div>
          <div className={`mt-1 text-lg font-semibold ${ACCENT_CLASS[s.accent ?? 'neutral']}`}>{s.value}</div>
        </div>
      ))}
    </div>
  );
}
