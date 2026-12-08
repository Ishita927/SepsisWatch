export default function SHAPHeatmap({ temporal }) {
  const { features, hours, values } = temporal        // values: [24][21]
  const maxAbs = Math.max(...values.flat().map(Math.abs)) || 1
  const color = v => {
    const a = Math.min(Math.abs(v) / maxAbs, 1)
    return v >= 0 ? `rgba(220,38,38,${a})` : `rgba(37,99,235,${a})`
  }

  return (
    <div className="overflow-x-auto">
      <table className="text-[10px] border-separate border-spacing-0.5">
        <thead>
          <tr>
            <th />
            {hours.map(h => (
              <th key={h} className="font-normal text-slate-400 px-0.5">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {features.map((f, j) => (
            <tr key={f}>
              <td className="pr-2 text-right text-slate-300 whitespace-nowrap">{f}</td>
              {values.map((row, t) => (
                <td key={t}
                    title={`${f} @ hour ${hours[t]}: ${row[j].toFixed(4)}`}
                    className="w-5 h-5 rounded-sm"
                    style={{ background: color(row[j]) }} />
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}