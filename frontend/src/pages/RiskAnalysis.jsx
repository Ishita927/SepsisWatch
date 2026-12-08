import { useEffect, useState } from 'react'
import { listSavedExplanations, getSavedExplanation } from '../services/predictionService'
import SHAPChart from '../components/SHAPChart'
import SHAPHeatmap from '../components/SHAPHeatmap'

export default function RiskAnalysis() {
  const [saved, setSaved] = useState([])
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    listSavedExplanations().then(setSaved).catch(() => setError('Could not load saved explanations'))
  }, [])

  const open = async item => {
    setError(null)
    try {
      setData(await getSavedExplanation(item.patient_id, item.prediction_hour))
    } catch {
      setData(null)
      setError('Detailed SHAP explanation is not available for this patient until it is calculated.')
    }
  }

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 p-6 space-y-6">
      <h1 className="text-2xl font-bold">Risk analysis – SHAP explanations</h1>

      <div className="flex flex-wrap gap-3">
        {saved.map(s => (
          <button key={`${s.patient_id}-${s.prediction_hour}`} onClick={() => open(s)}
                  className="rounded-lg border border-slate-600 px-4 py-2 hover:bg-slate-800 text-left">
            <div className="font-semibold">Patient {s.patient_id}</div>
            <div className="text-xs text-slate-400">
              hour {s.prediction_hour} · risk {(s.probability * 100).toFixed(1)}%
            </div>
          </button>
        ))}
      </div>

      {error && <p className="text-amber-400">{error}</p>}

      {data && (
        <>
          <div className="rounded-lg bg-slate-800 p-4">
            <div>Risk probability: <b>{(data.probability * 100).toFixed(1)}%</b> ·
              threshold {data.threshold} ·
              model label: <b>{data.predicted_label ? 'above threshold' : 'below threshold'}</b>
            </div>
            <p className="text-xs text-slate-400 mt-2">{data.interpretation_note}</p>
          </div>

          <section className="rounded-lg bg-slate-800 p-4">
            <h2 className="font-semibold mb-2">Top contributing features (sum over 24 h)</h2>
            <p className="text-xs text-slate-400 mb-2">
              <span className="text-red-500">■</span> raises model output ·{' '}
              <span className="text-blue-500">■</span> lowers model output
            </p>
            <SHAPChart features={data.features} />
          </section>

          <section className="rounded-lg bg-slate-800 p-4">
            <h2 className="font-semibold mb-2">Temporal heatmap (hour-by-hour)</h2>
            <SHAPHeatmap temporal={data.temporal} />
          </section>

          <section className="rounded-lg bg-slate-800 p-4 overflow-x-auto">
            <h2 className="font-semibold mb-2">Feature details</h2>
            <table className="text-sm w-full">
              <thead className="text-slate-400 text-left">
                <tr><th>#</th><th>Feature</th><th>Group</th><th>SHAP</th><th>|SHAP|</th><th>Direction</th></tr>
              </thead>
              <tbody>
                {data.features.map(f => (
                  <tr key={f.feature} className="border-t border-slate-700">
                    <td>{f.rank}</td><td>{f.feature}</td><td>{f.group}</td>
                    <td>{f.shap_value.toFixed(4)}</td>
                    <td>{f.absolute_shap_value.toFixed(4)}</td>
                    <td>{f.direction}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}
    </div>
  )
}