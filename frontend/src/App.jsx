import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import Controls from "./components/Controls";
import HouseChart from "./components/HouseChart";
import LedgerPanel from "./components/LedgerPanel";
import { Balances, MarketPanel, TradeFeed } from "./components/Panels";

export default function App() {
  const [data, setData] = useState(null);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(500);
  const [error, setError] = useState(null);
  const busy = useRef(false);

  // Fetch everything the dashboard shows, in parallel
  const refresh = useCallback(async () => {
    const [state, houses, market, trades, balances, ledger, verify, devices] = await Promise.all([
      api.get("/sim/state"),
      api.get("/houses"),
      api.get("/market/current"),
      api.get("/trades?limit=10"),
      api.get("/balances"),
      api.get("/ledger?limit=8"),
      api.get("/ledger/verify"),
      api.get("/devices"),
    ]);
    const readings = await Promise.all(houses.map((h) => api.get(`/houses/${h.id}/readings`)));
    setData({ state, houses, market, trades, balances, ledger, verify, devices, readings });
    if (state.done) setPlaying(false);
  }, []);

  // Run one action, then refresh. Ignore clicks and ticks while a request is in flight.
  const act = useCallback(
    async (action) => {
      if (busy.current) return;
      busy.current = true;
      try {
        await action();
        await refresh();
        setError(null);
      } catch (e) {
        setError(e.message);
        setPlaying(false);
      } finally {
        busy.current = false;
      }
    },
    [refresh],
  );

  useEffect(() => {
    act(async () => {}); // initial load
  }, [act]);

  // The frontend is the clock: while playing, advance one interval per tick
  useEffect(() => {
    if (!playing) return undefined;
    const timer = setInterval(() => act(() => api.post("/sim/step")), speed);
    return () => clearInterval(timer);
  }, [playing, speed, act]);

  if (!data) return <p className="status">{error ?? "Loading..."}</p>;
  const { state, houses, market, trades, balances, ledger, verify, devices, readings } = data;

  return (
    <main className="app">
      <header>
        <h1>P2P Solar Microgrid</h1>
        <p className="muted">
          Simulated houses trade surplus solar in a 15-minute double auction. Every trade is
          recorded in a hash-chained ledger.
        </p>
      </header>
      {error && <p className="error">{error}</p>}
      <Controls
        state={state}
        playing={playing}
        speed={speed}
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onStep={() => act(() => api.post("/sim/step"))}
        onReset={() => {
          setPlaying(false);
          act(() => api.post("/sim/reset"));
        }}
        onSpeed={setSpeed}
      />
      <section className="grid">
        {houses.map((h, i) => (
          <HouseChart key={h.id} house={h} data={readings[i]} status={devices[h.id]} />
        ))}
      </section>
      <section className="grid">
        <MarketPanel market={market} />
        <Balances balances={balances} />
      </section>
      <section className="grid">
        <TradeFeed trades={trades} />
        <LedgerPanel
          ledger={ledger}
          verify={verify}
          onTamper={() => act(() => api.post("/ledger/tamper?idx=0&kwh=50"))}
        />
      </section>
    </main>
  );
}
