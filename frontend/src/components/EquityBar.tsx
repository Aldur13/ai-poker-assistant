interface EquityBarProps {
  win: number;
  tie: number;
  loss: number;
  equity: number;
}

export function EquityBar({ win, tie, loss, equity }: EquityBarProps) {
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between">
        <span className="text-xs font-medium tracking-wide text-neutral-400 uppercase">
          Win / Tie / Loss
        </span>
        <span className="text-sm font-semibold text-amber-400">{equity.toFixed(1)}% equity</span>
      </div>
      <div className="flex h-4 w-full overflow-hidden rounded-full bg-neutral-800">
        {win > 0 && <div className="bg-emerald-500" style={{ width: `${win}%` }} title={`Win ${win.toFixed(1)}%`} />}
        {tie > 0 && <div className="bg-neutral-400" style={{ width: `${tie}%` }} title={`Tie ${tie.toFixed(1)}%`} />}
        {loss > 0 && <div className="bg-red-600" style={{ width: `${loss}%` }} title={`Loss ${loss.toFixed(1)}%`} />}
      </div>
      <div className="mt-1.5 flex justify-between text-xs text-neutral-400">
        <span className="text-emerald-400">Win {win.toFixed(1)}%</span>
        <span className="text-neutral-300">Tie {tie.toFixed(1)}%</span>
        <span className="text-red-400">Loss {loss.toFixed(1)}%</span>
      </div>
    </div>
  );
}
