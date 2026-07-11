# Poker AI Assistant

A decision-support and research tool for Texas Hold'em. Enter a live hand and it computes
equity via Monte Carlo simulation over a real tracked 52-card deck, recommends an action
with EV math, and explains the reasoning. A separate self-play simulator runs AI agents
against each other and learns from the outcomes — strategy, bluffing, and opponent
modeling — with the learning visible in real time.

Built as a hackathon project. Not a screen scraper, not an auto-player, not a tool for
online-poker automation — see [Ethics](#ethics) below.

## Features

The system implements eight core features, each mapped to a page and a backend module:

| # | Feature | Where it lives |
|---|---|---|
| 1 | **Decision engine** — pot odds, EV per action (fold/check/call/raise), argmax recommendation with confidence from MC variance | Assistant page · `backend/app/advisor/decision.py` |
| 2 | **Deck/card engine** — a real 52-card deck tracker; removing a card twice or dealing past the deck raises, so impossible states are structurally unreachable | Tracker page, CardPicker · `backend/app/engine/cards.py`, `deck.py` |
| 3 | **Equity engine** — seeded Monte Carlo rollouts (default 5,000 iterations) over the tracked deck, with optional opponent-range weighting | Assistant page · `backend/app/engine/equity.py`, `ranges.py` |
| 4 | **Game engine** — full NLHE hand loop: blinds, four betting streets, legal-action validation, side pots, chip-conservation assertion every hand | Simulator page · `backend/app/sim/game.py`, `betting.py` |
| 5 | **Learning** — bucketed tabular RL (state abstraction + Monte Carlo returns + softmax/exploration-floor policy), fully inspectable and plottable | Simulator → Learning tab · `backend/app/learning/policy.py`, `trainer.py`, `abstraction.py` |
| 6 | **Bluff system** — bets/raises made with low equity are tagged as bluffs; success rate tracked per state bucket and fed back into the learning agent's bluff frequency | Simulator → Learning tab · `backend/app/learning/bluff.py` |
| 7 | **Opponent modeling** — rolling VPIP / PFR / aggression-factor / fold-to-raise per agent, with a tight-loose × passive-aggressive style label | Simulator → Learning tab · `backend/app/learning/opponents.py` |
| 8 | **Explainer** — deterministic template engine (no LLM) that renders hand strength, draws/outs, card-removal effects, pot odds vs. equity, position, and learned-policy notes as an ordered reasoning list | Assistant page · `backend/app/advisor/explain.py` |

Outs/draw detection uses exact combinatorics (e.g. `outs/47` on the flop), cross-checked
against the Monte Carlo result.

## Architecture

```
┌────────────────────────── Frontend (React/TS/Vite) ──────────────────────────┐
│  Assistant page      Simulator page        Card Tracker page                 │
│  (input → analysis)  (live WS dashboard)   (deck grid, probabilities)        │
└──────────────┬───────────────────┬──────────────────────────────────────────┘
               │ REST /api/*       │ WS /ws/simulation
┌──────────────▼───────────────────▼──────────────────────────────────────────┐
│                        FastAPI (backend/app/api)                             │
├──────────────────────────────────────────────────────────────────────────────┤
│ engine/    Card, Deck (52-card tracker), HandEvaluator, EquityCalculator(MC), │
│            RangeModel (opponent range weighting), outs/draws analyzer        │
│ advisor/   DecisionEngine (pot odds, EV, action choice), Explainer            │
│ sim/       GameEngine (full NLHE hand: blinds→showdown, side pots),           │
│            Agents (Random/Tight/Loose/Aggressive/Learning), SimRunner         │
│ learning/  StateAbstraction, PolicyTable, Trainer, BluffTracker,               │
│            OpponentProfiler (VPIP/PFR/AF)                                     │
│ db/        SQLAlchemy models + repo layer (SQLite file: poker.db)             │
└──────────────────────────────────────────────────────────────────────────────┘
```

Two ways to run it (see [Setup](#setup--run) below):

- **Dev mode**: Vite dev server (`:5173`) proxies `/api` and `/ws` to FastAPI (`:8000`).
- **Single-server mode**: FastAPI serves the built frontend directly from `:8000` — no Vite,
  no proxy, one process. This is what `backend/run_app.py` launches, and the intended shape
  for a future packaged executable.

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Backend | Python 3.11+ / FastAPI / uvicorn | All math/simulation/learning is Python-native; FastAPI gives async, WebSockets (live sim progress), and auto OpenAPI docs. |
| Hand evaluator | `treys` + a thin wrapper | Pure Python (no C build tools needed on Windows), battle-tested, ~100k+ evals/sec. The wrapper isolates it so a faster evaluator could be swapped in later without touching callers. |
| Equity engine | Custom Monte Carlo on top of `treys` | Full control over deck tracking, opponent range weighting, and seeded reproducibility for tests. |
| Learning | Tabular RL with state abstraction (Monte Carlo returns + softmax/regret-matching policy) | Trains in minutes on CPU, fully inspectable (feeds the Explainer and the learning-curve chart directly), no ML infra or GPU dependency. Deep RL or full CFR is a multi-week project and a black box on stage — see the design note in the plan for the full rationale. |
| Database | SQLite via SQLAlchemy (WAL mode) | Zero setup, single file, handles the hand-history/policy tables fine at this scale, trivially demoable. |
| Frontend | React 18 + TypeScript + Vite + Tailwind CSS | Fast dev loop, a dark poker-table theme falls out of Tailwind easily, responsive by default. Charts via Recharts. |
| Frontend ↔ Backend | REST for analysis, WebSocket for live simulation progress | The simulator streams games-played/win-rate ticks — much better live-demo material than polling. |

## Setup & run

Prerequisites: Python 3.11+, Node 18+.

```
# backend
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

# frontend
cd ../frontend
npm install
```

### Dev mode (two servers, hot reload)

```
# terminal 1
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# terminal 2
cd frontend
npm run dev
```

Open http://localhost:5173.

### Single-server mode

```
cd frontend
npm run build

cd ../backend
.venv\Scripts\python.exe run_app.py
```

This builds the frontend once, then starts FastAPI on `127.0.0.1:8000` serving both the API
and the built static assets, and opens your default browser to it. `POKER_STATIC_DIR` can
override where the built frontend is looked up (otherwise it checks the sibling
`frontend/dist/`, then a `static/` folder next to the backend package — the layout a future
packaged executable would use).

### Demo data

On first run, if `backend/poker.db` doesn't exist yet, it's seeded automatically from
`backend/poker.pretrained.db` — a committed demo asset produced by 50,000 hands of headless
self-play (see `backend/scripts/pretrain.py`), so the Simulator's Learning tab shows a
policy table and learning curve immediately instead of a cold start. To retrain from
scratch, delete `backend/poker.db` and it will be reseeded from the same pretrained
snapshot, or run the pretrain script yourself:

```
cd backend
.venv\Scripts\python.exe scripts\pretrain.py --hands 50000 --seats 6 --seed 42
```

## Demo script (~3 minutes)

1. **Assistant** — enter hole cards `As Ks`, board `Qs Td 3c`. Point out: three spades are
   visible between hand and board (As, Ks, Qs), but that's only three of a suit — a flush
   draw needs four, so despite the spade-heavy board there is no flush draw here, and the
   Explainer correctly lists a gutshot and two overcards instead. Show the recommended
   action, EV per action, and the reasoning list.
2. **Simulator** — start a small learning-enabled run (a few hundred hands) with a mix of
   rule-based agents and one Learning seat. Watch the live dashboard (hands/sec, per-agent
   net chips, recent hands) update over the WebSocket, then switch to the Learning tab to
   show the already-trained policy table (600+ states from the pretrained DB), the learning
   curve, and the bluff success rate climbing as more hands are played.
3. **Tracker** — mark two Kings known and point out the combo note ("2 Kings visible: 1/6
   pocket Kings combos remain"), then show the remaining-by-rank/suit bars updating live.

## Tests

```
cd backend
.venv\Scripts\python.exe -m pytest

cd ../frontend
npm run build   # tsc -b && vite build — type-checks and bundles
npm run lint    # oxlint
```

112 backend tests cover the evaluator (golden hands, wheel straights, board-plays ties),
equity (seeded MC vs. published preflop/flop numbers), deck invariants (no duplicate deals),
betting/side pots (chip conservation across thousands of random hands), the learning system
(policy table sanity, bluff tracking, opponent profiling), and the API layer (impossible
inputs rejected, WS ticks, DB round-trips).

## Ethics

This tool is decision-support and research software. It runs entirely on hands you enter
yourself; it does not read a screen, connect to any online poker client, or place bets on
your behalf. It is not intended for use at the table during real-money online play, where
the use of assistance tools typically violates the platform's terms of service. The
self-play simulator only plays synthetic agents against each other for research into
strategy, bluffing, and opponent modeling.
