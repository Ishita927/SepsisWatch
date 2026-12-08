import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { getPatient } from "../services/patientService";
import { getPatientReports, generateReport } from "../services/reportService";
import Panel from "../components/Panel";
import { Loading, ErrorBox, Empty } from "../components/Feedback";
import { pct } from "../utils/risk";

function Section({ title, children }) {
  return (
    <div className="mt-6">
      <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-300">{title}</h3>
      <div className="mt-2 text-sm leading-relaxed text-slate-400">{children}</div>
    </div>
  );
}

function Bullets({ items, empty }) {
  if (!items?.length) return <p className="text-slate-500">{empty}</p>;
  return (
    <ul className="list-disc space-y-1 pl-5">
      {items.map((t, i) => <li key={i}>{t}</li>)}
    </ul>
  );
}

// 24 coloured cells: red = pushes the model output up, blue = pushes it down
function HeatStrip({ values, hours }) {
  const max = Math.max(...values.map((v) => Math.abs(v)), 1e-9);
  return (
    <div className="flex gap-px">
      {values.map((v, i) => {
        const a = 0.12 + 0.88 * (Math.abs(v) / max);
        return (
          <div key={i} className="heat h-4 flex-1 rounded-sm"
            title={`ICU hour ${hours?.[i] ?? i + 1}: ${v}`}
            style={{ background: v >= 0 ? `rgba(239,68,68,${a})` : `rgba(59,130,246,${a})` }} />
        );
      })}
    </div>
  );
}

function ReportView({ report }) {
  const r = report.report;
  const ps = r.prediction_summary;
  const factors = r.key_contributing_factors ?? [];
  const maxAbs = Math.max(...factors.map((f) => Math.abs(f.shap_value)), 1e-9);
  const t = r.shap_temporal;

  return (
    <div className="print-area">
      <h2 className="text-xl font-bold text-white">{r.report_title}</h2>
      <p className="text-xs text-slate-500">
        Patient {r.patient_id} · generated {new Date(r.generated_at).toLocaleString()} ·
        model {ps.model_version} · based on the prediction at ICU hour {ps.prediction_hour}
      </p>

      <Section title="Current model prediction">
        <div className="grid grid-cols-2 gap-4 rounded-lg border border-slate-800 bg-slate-950 p-4 md:grid-cols-4">
          <div><p className="text-xs text-slate-500">Model risk</p><p className="text-xl font-bold text-white">{pct(ps.risk_probability)}</p></div>
          <div><p className="text-xs text-slate-500">Threshold</p><p className="text-xl font-bold text-white">{ps.threshold}</p></div>
          <div><p className="text-xs text-slate-500">Predicted label</p><p className="text-xl font-bold text-white">{ps.predicted_label === 1 ? "Positive" : "Negative"}</p></div>
          <div><p className="text-xs text-slate-500">Prediction hour</p><p className="text-xl font-bold text-white">{ps.prediction_hour}</p></div>
        </div>
      </Section>

      <Section title={`Risk interpretation (trend: ${r.risk_interpretation?.risk_trajectory ?? "n/a"})`}>
        <p>{r.risk_interpretation?.summary}</p>
      </Section>

      <Section title="Confidence limitations">
        <Bullets items={r.risk_interpretation?.confidence_limitations} empty="None stated." />
      </Section>

      <Section title="Key SHAP contributors (summed over the 24-hour window)">
        {factors.length === 0 ? (
          <p className="text-slate-500">No SHAP explanation is stored for this prediction.</p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-500">
                <th className="pb-2">Feature</th><th className="pb-2">SHAP</th>
                <th className="pb-2 w-32"> </th><th className="pb-2">Interpretation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 align-top">
              {factors.map((f) => (
                <tr key={f.feature}>
                  <td className="py-2 pr-3 font-medium text-slate-200">{f.feature}</td>
                  <td className="py-2 pr-3">{f.shap_value}</td>
                  <td className="py-2 pr-3">
                    <div className={`heat h-2 rounded ${f.shap_value >= 0 ? "bg-red-500/70" : "bg-blue-500/70"}`}
                      style={{ width: `${(Math.abs(f.shap_value) / maxAbs) * 100}%` }} />
                  </td>
                  <td className="py-2">{f.interpretation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Section>

      <Section title="SHAP across the 24-hour window">
        {!t ? (
          <p className="text-slate-500">Hour-by-hour SHAP is not stored for this prediction.</p>
        ) : (
          <>
            <p className="mb-3">{r.shap_temporal_summary}</p>
            <div className="space-y-2">
              {t.features.map((f) => (
                <div key={f.feature} className="flex items-center gap-3">
                  <span className="w-28 shrink-0 text-xs text-slate-300">{f.feature}</span>
                  <div className="flex-1"><HeatStrip values={f.values} hours={t.hours} /></div>
                </div>
              ))}
              <p className="text-xs text-slate-500">
                Left = ICU hour {t.hours[0]}, right = ICU hour {t.hours[t.hours.length - 1]} (prediction hour).
                Red pushes the model output up, blue pushes it down. Hover a cell for its value.
              </p>
            </div>
          </>
        )}
      </Section>

      <Section title="Patient history">
        <p>{r.patient_history_analysis || "No history analysis."}</p>
      </Section>

      <Section title="Clinical attention areas">
        <Bullets items={r.clinical_attention_areas} empty="None identified from the supplied evidence." />
      </Section>

      <Section title="Clinical references">
        {(r.clinical_references ?? []).length === 0
          ? <p className="text-slate-500">No approved references were used.</p>
          : <ul className="list-disc space-y-1 pl-5">
              {r.clinical_references.map((c) => <li key={c.id}>{c.title} ({c.source}, {c.year})</li>)}
            </ul>}
      </Section>

      <Section title="Missing information">
        <Bullets items={r.missing_information} empty="None listed." />
      </Section>

      <Section title="Clinician review notes">
        <Bullets items={r.recommendations_for_clinician_review} empty="None." />
      </Section>

      <p className="mt-8 rounded-lg border border-amber-500/30 bg-amber-500/5 p-3 text-xs text-amber-300">
        {r.disclaimer} This is not a signed clinical assessment.
      </p>
    </div>
  );
}

export default function PatientReports() {
  const { patientId } = useParams();
  const [reload, setReload] = useState(0);
  const [selected, setSelected] = useState(null);
  const [generating, setGenerating] = useState(false);
  const [genError, setGenError] = useState("");

  const patient = useApi(() => getPatient(patientId), [patientId]);
  const reports = useApi(() => getPatientReports(patientId), [patientId, reload]);

  const generate = async () => {
    setGenerating(true);
    setGenError("");
    try {
      const { data } = await generateReport(patientId);
      setSelected(data.id);
      setReload((n) => n + 1);
    } catch (e) {
      setGenError(e.response?.data?.detail || e.message);
    } finally {
      setGenerating(false);
    }
  };

  if (patient.loading && !patient.data) return <Loading />;
  if (patient.error) return <ErrorBox message={patient.error} />;

  const list = Array.isArray(reports.data) ? reports.data : [];
  const current = list.find((x) => x.id === selected) ?? list[0];

  return (
    <div className="space-y-4">
      <div className="no-print flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to={`/patients/${patientId}`} className="text-xs text-blue-400">← Patient {patient.data.patient_code}</Link>
          <h1 className="text-2xl font-bold text-white">Agentic AI report</h1>
        </div>
        <div className="flex gap-2">
          {current?.status === "completed" && (
            <button onClick={() => window.print()}
              className="rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-200 hover:bg-slate-800">
              Print / Save as PDF
            </button>
          )}
          <button onClick={generate} disabled={generating}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-500 disabled:opacity-50">
            {generating ? "Gemini is writing the report (up to a minute)..." : "Generate report"}
          </button>
        </div>
      </div>

      {genError && <ErrorBox message={genError} />}
      {reports.error && <ErrorBox message={reports.error} />}

      <div className="grid gap-4 lg:grid-cols-4">
        <Panel title="Previous reports" className="no-print lg:col-span-1">
          {list.length === 0 ? <Empty title="No reports yet" /> : (
            <ul className="space-y-2">
              {list.map((x) => (
                <li key={x.id}>
                  <button onClick={() => setSelected(x.id)}
                    className={`w-full rounded-lg border px-3 py-2 text-left text-xs ${
                      current?.id === x.id ? "border-blue-500 bg-blue-500/10" : "border-slate-800 hover:bg-slate-800"}`}>
                    <span className="block text-slate-200">{new Date(x.created_at).toLocaleString()}</span>
                    <span className={x.status === "completed" ? "text-green-400" : "text-red-400"}>{x.status}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel className="lg:col-span-3">
          {!current ? <Empty title="No report selected">Click "Generate report" to create one.</Empty>
            : current.status === "completed" ? <ReportView report={current} />
            : <ErrorBox message={`Report generation failed: ${current.error_message || "unknown error"}`} />}
        </Panel>
      </div>
    </div>
  );
}