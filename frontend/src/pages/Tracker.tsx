export function Tracker() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-16 text-center">
      <h2 className="text-2xl font-semibold text-amber-400">Card Tracker</h2>
      <p className="mt-3 text-neutral-400">
        A live 52-card deck grid with remaining-combo probabilities arrives in Phase 6. The
        backend endpoint (<code className="text-neutral-300">POST /api/deck/track</code>) is
        already live.
      </p>
    </div>
  );
}
