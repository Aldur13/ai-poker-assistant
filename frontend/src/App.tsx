import { NavLink, Route, Routes } from 'react-router-dom';
import { Assistant } from './pages/Assistant';
import { Simulator } from './pages/Simulator';
import { Tracker } from './pages/Tracker';

const NAV_ITEMS = [
  { to: '/', label: 'Assistant', end: true },
  { to: '/simulator', label: 'Simulator', end: false },
  { to: '/tracker', label: 'Tracker', end: false },
];

function App() {
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-40 border-b border-white/10 bg-black/40 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-2">
            <span className="text-xl">🂡</span>
            <span className="font-semibold tracking-tight text-amber-400">Poker Assistant</span>
          </div>
          <nav className="flex gap-1">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `rounded-md px-3 py-1.5 text-sm font-medium transition ${
                    isActive
                      ? 'bg-amber-500/15 text-amber-400'
                      : 'text-neutral-400 hover:bg-white/5 hover:text-neutral-200'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      <main>
        <Routes>
          <Route path="/" element={<Assistant />} />
          <Route path="/simulator" element={<Simulator />} />
          <Route path="/tracker" element={<Tracker />} />
        </Routes>
      </main>
    </div>
  );
}

export default App;
