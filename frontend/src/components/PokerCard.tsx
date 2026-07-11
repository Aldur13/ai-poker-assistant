import { parseCard } from '../lib/cards';

interface PokerCardProps {
  card: string | null;
  label?: string;
  size?: 'sm' | 'md' | 'lg';
  onClick?: () => void;
  disabled?: boolean;
}

const SIZE_CLASSES: Record<NonNullable<PokerCardProps['size']>, string> = {
  sm: 'w-10 h-14 text-sm',
  md: 'w-14 h-20 text-lg',
  lg: 'w-20 h-28 text-2xl',
};

export function PokerCard({ card, label, size = 'md', onClick, disabled }: PokerCardProps) {
  const dims = SIZE_CLASSES[size];

  if (!card) {
    return (
      <button
        type="button"
        onClick={onClick}
        disabled={disabled}
        className={`${dims} flex flex-col items-center justify-center rounded-lg border-2 border-dashed
          border-amber-500/30 bg-black/20 text-amber-500/50 transition
          hover:border-amber-400/60 hover:text-amber-400 disabled:cursor-not-allowed disabled:opacity-40`}
      >
        <span className="text-xl leading-none">+</span>
        {label && <span className="mt-1 text-[10px] tracking-wide uppercase">{label}</span>}
      </button>
    );
  }

  const { rank, suit } = parseCard(card);

  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={`${dims} flex flex-col justify-between rounded-lg border border-neutral-300 bg-white
        px-1.5 py-1 shadow-md transition hover:-translate-y-0.5 hover:shadow-lg
        disabled:cursor-not-allowed disabled:opacity-60`}
    >
      <span className={`font-bold leading-none ${suit.colorClass}`}>{rank}</span>
      <span className={`self-end text-2xl leading-none ${suit.colorClass}`}>{suit.symbol}</span>
    </button>
  );
}
