const short = (h) => `${h.slice(0, 8)}…${h.slice(-4)}`;

export default function LedgerPanel({ ledger, verify, onTamper }) {
  const ok = verify.valid;
  return (
    <div className="card">
      <h3>
        Ledger <span className={`badge ${ok ? "ok" : "bad"}`}>{ok ? "chain valid" : "TAMPERED"}</span>
      </h3>
      {!ok && (
        <p className="error">
          {verify.reason}
          {verify.broken_at != null && ` (block ${verify.broken_at})`}
        </p>
      )}
      <p className="muted">
        Head: <code>{short(ledger.head)}</code>
      </p>
      {ledger.blocks.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Trade</th>
              <th>Hash</th>
            </tr>
          </thead>
          <tbody>
            {[...ledger.blocks].reverse().map((b) => (
              <tr key={b.idx}>
                <td>{b.idx}</td>
                <td>
                  {b.payload.seller} → {b.payload.buyer}, {b.payload.kwh} kWh
                </td>
                <td>
                  <code>{short(b.hash)}</code>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <button onClick={onTamper} disabled={ledger.blocks.length === 0}>
        Tamper with block 0
      </button>
      <p className="muted">Reset the day to repair the ledger.</p>
    </div>
  );
}
