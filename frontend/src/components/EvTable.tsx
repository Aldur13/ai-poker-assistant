import type { EvByAction } from '../types';

interface EvTableProps {
  ev: EvByAction;
  best: string;
}

const ORDER: (keyof EvByAction)[] = ['FOLD', 'CHECK', 'CALL', 'RAISE'];

export function EvTable({ ev, best }: EvTableProps) {
  const rows = ORDER.filter((k) => ev[k] !== null && ev[k] !== undefined);

  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="text-left text-xs tracking-wide text-neutral-400 uppercase">
          <th className="pb-1.5 font-medium">Action</th>
          <th className="pb-1.5 text-right font-medium">EV</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((k) => {
          const value = ev[k] as number;
          const isBest = k === best;
          return (
            <tr
              key={k}
              className={`border-t border-white/5 ${isBest ? 'text-amber-400' : 'text-neutral-300'}`}
            >
              <td className="py-1 font-medium">
                {k}
                {isBest && <span className="ml-1.5 text-[10px]">★</span>}
              </td>
              <td className="py-1 text-right font-mono">
                {value >= 0 ? '+' : ''}
                {value.toFixed(2)}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
