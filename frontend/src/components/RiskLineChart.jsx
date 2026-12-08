import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

/** Stored model probabilities by hour. Hours with no stored prediction stay empty: nothing is filled in. */
export default function RiskLineChart({ points, threshold, currentHour, firstHour, lastHour, showThreshold = true, height = 300 }) {
  if (!points?.length) return <p className="text-sm text-slate-500">No predictions yet.</p>;
  const lo = firstHour ?? points[0].prediction_hour;
  const hi = lastHour ?? points[points.length - 1].prediction_hour;
  const byHour = new Map(points.map((p) => [p.prediction_hour, p.risk_probability]));
  const end = currentHour ?? hi;
  const data = [];
  for (let h = lo; h <= end; h++) data.push({ hour: h, risk: byHour.has(h) ? byHour.get(h) : null });
  const pct = (v) => `${(v * 100).toFixed(0)}%`;

  return (
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 10, right: 20, left: 0, bottom: 10 }}>
          <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
          <XAxis dataKey="hour" type="number" domain={[lo, hi]} allowDecimals={false} tick={{ fill: "#94a3b8", fontSize: 12 }} />
          <YAxis tickFormatter={pct} tick={{ fill: "#94a3b8", fontSize: 12 }}
            domain={[0, (max) => Math.max((threshold || 0.33) * 1.5, Math.ceil(max * 20) / 20)]} />
          <Tooltip formatter={(v) => `${(v * 100).toFixed(1)}%`} labelFormatter={(h) => `Hour ${h}`}
            contentStyle={{ background: "#0f172a", border: "1px solid #334155" }} />
          {showThreshold && threshold != null && (
            <ReferenceLine y={threshold} stroke="#f59e0b" strokeDasharray="6 4"
              label={{ value: `threshold ${(threshold * 100).toFixed(0)}%`, fill: "#f59e0b", fontSize: 11, position: "insideTopRight" }} />
          )}
          {currentHour != null && <ReferenceLine x={currentHour} stroke="#94a3b8" strokeDasharray="2 2" />}
          <Line type="monotone" dataKey="risk" stroke="#3b82f6" strokeWidth={2} dot={{ r: 3 }} connectNulls={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}