export default function Controls({
  state,
  playing,
  speed,
  onPlay,
  onPause,
  onStep,
  onReset,
  onSpeed,
}) {
  const pct = (state.interval / state.total_intervals) * 100;
  return (
    <section className="card controls">
      <div className="buttons">
        {playing ? (
          <button onClick={onPause}>Pause</button>
        ) : (
          <button onClick={onPlay} disabled={state.done}>
            Play
          </button>
        )}
        <button onClick={onStep} disabled={playing || state.done}>
          Step
        </button>
        <button onClick={onReset}>Reset</button>
        <label>
          Speed{" "}
          <select value={speed} onChange={(e) => onSpeed(Number(e.target.value))}>
            <option value={1000}>Slow</option>
            <option value={500}>Normal</option>
            <option value={150}>Fast</option>
          </select>
        </label>
      </div>
      <div className="clock">
        <strong>{state.done ? "Day complete" : `Next: ${state.time}`}</strong>
        <span className="muted">
          interval {state.interval} / {state.total_intervals} · seed {state.seed}
        </span>
      </div>
      <progress value={pct} max="100" />
    </section>
  );
}
