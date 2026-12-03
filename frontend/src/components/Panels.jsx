const money = (v) => (v == null ? "-" : v.toFixed(2));
const clock = (i) =>
  `${String(Math.floor(i / 4)).padStart(2, "0")}:${String((i % 4) * 15).padStart(2, "0")}`;

export function MarketPanel({ market }) {
  return (
    <div className="card">
      <h3>
        Market {market && <span className="muted">· {market.time}</span>}
      </h3>
      {market?.missing?.length > 0 && (
        <p className="error">No reading from: {market.missing.join(", ")}</p>
      )}
      {market ? (
        <dl className="stats">
          <div>
            <dt>Clearing price</dt>
            <dd>{market.price == null ? "no trade" : money(market.price)}</dd>
          </div>
          <div>
            <dt>Supply (kWh)</dt>
            <dd>{money(market.supply_kwh)}</dd>
          </div>
          <div>
            <dt>Demand (kWh)</dt>
            <dd>{money(market.demand_kwh)}</dd>
          </div>
          <div>
            <dt>Traded P2P (kWh)</dt>
            <dd>{money(market.p2p_kwh)}</dd>
          </div>
        </dl>
      ) : (
        <p className="muted">Press Play or Step to start.</p>
      )}
    </div>
  );
}

export function Balances({ balances }) {
  const ids = Object.keys(balances).sort();
  return (
    <div className="card">
      <h3>Balances</h3>
      {ids.length === 0 ? (
        <p className="muted">No trades yet.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>House</th>
              <th>Sold kWh</th>
              <th>Bought kWh</th>
              <th>Net</th>
            </tr>
          </thead>
          <tbody>
            {ids.map((id) => (
              <tr key={id}>
                <td>{id}</td>
                <td>{balances[id].kwh_sold}</td>
                <td>{balances[id].kwh_bought}</td>
                <td className={balances[id].net >= 0 ? "pos" : "neg"}>
                  {money(balances[id].net)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

export function TradeFeed({ trades }) {
  return (
    <div className="card">
      <h3>Latest trades</h3>
      {trades.length === 0 ? (
        <p className="muted">No trades yet.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Seller → Buyer</th>
              <th>kWh</th>
              <th>Price</th>
            </tr>
          </thead>
          <tbody>
            {[...trades].reverse().map((t) => (
              <tr key={t.block}>
                <td>{clock(t.interval)}</td>
                <td>
                  {t.seller} → {t.buyer}
                </td>
                <td>{t.kwh}</td>
                <td>{money(t.price)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
