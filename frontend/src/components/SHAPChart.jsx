import {
  BarChart, Bar, XAxis, YAxis, Tooltip, Cell, ReferenceLine,
  ResponsiveContainer, CartesianGrid,
} from 'recharts'

export default function SHAPChart({ features, topN = 10 }) {
  const data = features.slice(0, topN).map(f => ({
    name: f.feature,
    value: f.shap_value,
  }))

  return (
    <div style={{ height: data.length * 34 + 50 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ left: 20, right: 20 }}>
          <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
          <XAxis type="number" tick={{ fill: '#94a3b8', fontSize: 12 }} />
          <YAxis type="category" dataKey="name" width={110}
                 tick={{ fill: '#cbd5e1', fontSize: 12 }} />
          <ReferenceLine x={0} stroke="#64748b" />
          <Tooltip formatter={v => v.toFixed(4)} labelStyle={{ color: '#0f172a' }} />
          <Bar dataKey="value">
            {data.map(d => (
              <Cell key={d.name} fill={d.value >= 0 ? '#dc2626' : '#2563eb'} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}