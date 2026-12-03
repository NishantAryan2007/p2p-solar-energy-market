import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export default function HouseChart({ house, data, status }) {
  const role = house.pv_kw > 0 ? `${house.pv_kw} kW solar` : "consumer only";
  return (
    <div className="card">
      <h3>
        House {house.id} <span className="muted">{role}</span>{" "}
        <span className={`badge ${status === "online" ? "ok" : "bad"}`}>device {status}</span>
      </h3>
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={data} margin={{ top: 5, right: 10, left: -15, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
          <XAxis dataKey="time" interval={15} tick={{ fontSize: 11 }} />
          <YAxis tick={{ fontSize: 11 }} />
          <Tooltip />
          <Legend />
          <Line
            type="monotone"
            dataKey="gen_kwh"
            name="Generation (kWh)"
            stroke="#d98a00"
            dot={false}
            isAnimationActive={false}
          />
          <Line
            type="monotone"
            dataKey="load_kwh"
            name="Load (kWh)"
            stroke="#3b7dd8"
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
