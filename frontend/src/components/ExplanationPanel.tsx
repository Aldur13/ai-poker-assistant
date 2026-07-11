interface ExplanationPanelProps {
  lines: string[];
}

export function ExplanationPanel({ lines }: ExplanationPanelProps) {
  if (lines.length === 0) {
    return <p className="text-sm text-neutral-500">Run an analysis to see the reasoning.</p>;
  }
  return (
    <ol className="space-y-2">
      {lines.map((line, i) => (
        <li key={i} className="flex gap-2 text-sm text-neutral-200">
          <span className="mt-0.5 flex h-5 w-5 flex-none items-center justify-center rounded-full bg-amber-500/20 text-xs font-semibold text-amber-400">
            {i + 1}
          </span>
          <span>{line}</span>
        </li>
      ))}
    </ol>
  );
}
