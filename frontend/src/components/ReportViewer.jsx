import { AlertTriangle, FileText, Printer } from "lucide-react";

const TRAJECTORY = {
  increasing: { label: "Rising", cls: "bg-red-500/15 text-red-300" },
  decreasing: { label: "Falling", cls: "bg-emerald-500/15 text-emerald-300" },
  stable: { label: "Relatively stable", cls: "bg-slate-500/20 text-slate-300" },
  insufficient_data: { label: "Not enough data for a trend", cls: "bg-amber-500/15 text-amber-300" },
};

function Chips({ ids = [], index = {} }) {
  if (!ids.length) return null;
  return (
    <span className="ml-2 inline-flex flex-wrap gap-1 align-middle">
      {ids.map((id) => (
        <span key={id} title={index[id] || id}
          className="cursor-help rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-400">{id}</span>
      ))}
    </span>
  );
}

function Section({ title, children }) {
  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
      <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-400">{title}</h3>
      {children}
    </section>
  );
}

function StatementList({ items, index }) {
  if (!items?.length) return <p className="text-sm text-slate-500">None.</p>;
  return (
    <ul className="list-disc space-y-2 pl-5 text-sm text-slate-200">
      {items.map((s, i) => (
        <li key={i}>{s.statement}<Chips ids={s.evidence} index={index} /></li>
      ))}
    </ul>
  );
}

export default function ReportViewer({ data }) {
  const r = data.report;
  const idx = r.provenance.evidence_index;
  const p = r.prediction_summary;
  const traj = TRAJECTORY[r.risk_interpretation.risk_trajectory] || TRAJECTORY.insufficient_data;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold text-white">
            <FileText className="h-5 w-5 text-blue-400" /> {r.report_title}
          </h2>
          <p className="mt-1 text-sm text-slate-400">
            Patient {r.patient_id} · prediction hour {p.prediction_hour} · generated{" "}
            {new Date(r.generated_at).toLocaleString()}
            {data.cached && <span className="ml-2 rounded bg-slate-800 px-2 py-0.5 text-xs">saved report</span>}
          </p>
        </div>
        <button onClick={() => window.print()}
          className="flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-300 hover:bg-slate-800">
          <Printer className="h-4 w-4" /> Print
        </button>
      </div>

      <div className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-sm text-amber-200">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" /> {r.disclaimer}
      </div>

      <Section title="Prediction (copied from the stored model output)">
        <div className="flex flex-wrap items-end gap-x-10 gap-y-3">
          <div>
            <div className="text-4xl font-bold text-white">{(p.risk_probability * 100).toFixed(1)}%</div>
            <span className={`mt-1 inline-block rounded-full px-3 py-0.5 text-xs font-medium ${
              p.above_threshold ? "bg-orange-500/15 text-orange-300" : "bg-emerald-500/15 text-emerald-300"}`}>
              {p.above_threshold ? "Above threshold" : "Below threshold"}
            </span>
          </div>
          <div className="text-sm text-slate-300">
            <div>Threshold: <b>{p.threshold}</b></div>
            <div>Model label: <b>{p.predicted_label ? "Positive" : "Negative"}</b></div>
            <div className="text-xs text-slate-500">Model {p.model_version}</div>
          </div>
          <span className={`rounded-full px-3 py-1 text-xs font-medium ${traj.cls}`}>Trend: {traj.label}</span>
        </div>
      </Section>

      <Section title="Key findings"><StatementList items={r.key_findings} index={idx} /></Section>

      <Section title="Risk interpretation">
        <p className="text-sm leading-relaxed text-slate-200">{r.risk_interpretation.summary}</p>
        {r.risk_interpretation.confidence_limitations?.length > 0 && (
          <>
            <h4 className="mt-4 text-xs font-semibold uppercase text-slate-500">Confidence and limitations</h4>
            <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-300">
              {r.risk_interpretation.confidence_limitations.map((l, i) => <li key={i}>{l}</li>)}
            </ul>
          </>
        )}
      </Section>

      <Section title="Key contributing factors (SHAP)">
        {r.key_contributing_factors.length === 0 ? (
          <p className="text-sm text-slate-500">
            A detailed SHAP explanation has not been calculated for this prediction.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500">
                <tr><th className="pb-2 pr-3">#</th><th className="pb-2 pr-3">Feature</th>
                  <th className="pb-2 pr-3">SHAP</th><th className="pb-2">Interpretation</th></tr>
              </thead>
              <tbody>
                {r.key_contributing_factors.map((f) => (
                  <tr key={f.feature} className="border-t border-slate-800 align-top">
                    <td className="py-2 pr-3 text-slate-500">{f.rank}</td>
                    <td className="py-2 pr-3 font-medium text-slate-200">{f.feature}</td>
                    <td className={`py-2 pr-3 font-mono ${f.shap_value >= 0 ? "text-red-300" : "text-blue-300"}`}>
                      {f.shap_value >= 0 ? "+" : ""}{f.shap_value.toFixed(4)}
                    </td>
                    <td className="py-2 text-slate-300">{f.interpretation}<Chips ids={f.evidence} index={idx} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-2 text-xs text-slate-500">
              Positive values push the model output up, negative values push it down. They describe the
              model, not clinical cause.
            </p>
          </div>
        )}
      </Section>

      <Section title="Patient history analysis">
        <p className="text-sm leading-relaxed text-slate-200">{r.patient_history_analysis}</p>
      </Section>

      <Section title="Areas for clinician attention"><StatementList items={r.clinical_attention_areas} index={idx} /></Section>
      <Section title="Suggested review points"><StatementList items={r.recommendations_for_clinician_review} index={idx} /></Section>

      <Section title="Clinical references">
        {r.clinical_references.length === 0 ? (
          <p className="text-sm text-slate-500">No approved reference was used in this report.</p>
        ) : (
          <ul className="space-y-1 text-sm text-slate-200">
            {r.clinical_references.map((c) => (
              <li key={c.reference_id}>
                {c.url ? <a href={c.url} target="_blank" rel="noreferrer" className="text-blue-300 underline">{c.title}</a> : c.title}
                {c.source && <span className="text-slate-500"> · {c.source}</span>}
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title="Missing information">
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-300">
          {r.missing_information.map((m, i) => <li key={i}>{m}</li>)}
        </ul>
      </Section>

      <details className="rounded-xl border border-slate-800 bg-slate-900 p-5 text-sm text-slate-400">
        <summary className="cursor-pointer text-xs font-semibold uppercase tracking-wide">How this report was produced</summary>
        <p className="mt-3">
          Gemini model <b>{r.provenance.gemini_model}</b> · {r.provenance.attempts} attempt(s) · SHAP: {r.provenance.shap_source}.
          The prediction, threshold and SHAP numbers are copied from the database; the AI only wrote the wording,
          and every statement was checked against the evidence below.
        </p>
        <h4 className="mt-3 text-xs font-semibold uppercase text-slate-500">Evidence index</h4>
        <ul className="mt-1 space-y-0.5 text-xs">
          {Object.entries(idx).map(([k, v]) => <li key={k}><span className="font-mono text-slate-300">{k}</span> — {v}</li>)}
        </ul>
        <h4 className="mt-3 text-xs font-semibold uppercase text-slate-500">Tool calls</h4>
        <ul className="mt-1 space-y-0.5 text-xs">
          {r.provenance.tool_trace.map((t, i) => (
            <li key={i}>{t.ok ? "✓" : "✗"} {t.tool} · {t.ms} ms{t.error ? ` · ${t.error}` : ""}</li>
          ))}
        </ul>
      </details>
    </div>
  );
}