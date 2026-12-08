import { Link, useParams } from "react-router-dom";
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, ReferenceLine,
} from "recharts";
import { useApi } from "../hooks/useApi";
import { getPatient, getObservations } from "../services/patientService";
import { getPredictions } from "../services/predictionService";
import Panel from "../components/Panel";
import RiskBadge from "../components/RiskBadge";
import { Loading, ErrorBox, Empty } from "../components/Feedback";
import { pct, genderLabel, DEFAULT_THRESHOLD } from "../utils/risk";

const tip = { background: "#0f172a", border: "1px solid #1e293b", borderRadius: 8 };

const VITALS = [
  { key: "heart_rate", label: "Heart rate", unit: "bpm" },
  { key: "oxygen_saturation", label: "O2 saturation", unit: "%" },
  { key: "temperature", label: "Temperature", unit: "°C" },
  { key: "systolic_bp", label: "Systolic BP", unit: "mmHg" },
  { key: "mean_arterial_pressure", label: "MAP", unit: "mmHg" },
  { key: "diastolic_bp", label: "Diastolic BP", unit: "mmHg" },
  { key: "respiratory_rate", label: "Resp. rate", unit: "/min" },
];

function Field({ label, value }) {
  return (
    <div>
      <p className="text-xs uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-0.5 text-sm text-slate-200">{value ?? "—"}</p>
    </div>
  );
}

export default function PatientDetails() {
  const { patientId } = useParams();
  const patient = useApi(() => getPatient(patientId), [patientId]);
  const preds = useApi(() => getPredictions(patientId), [patientId]);
  const obs = useApi(() => getObservations(patientId), [patientId]);

  if (patient.loading && !patient.data) return <Loading />;
  if (patient.error) return <ErrorBox message={patient.error} />;

  const p = patient.data;
  const history = preds.data ?? [];
  const latest = history[history.length - 1];
  const threshold = latest?.threshold ?? DEFAULT_THRESHOLD;
  const observations = obs.data ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to="/patients" className="text-xs text-blue-400">← All patients</Link>
          <h1 className="text-2xl font-bold text-white">Patient {p.patient_code}</h1>
        </div>
        {/* E. Action panel */}
        <div className="flex flex-wrap gap-2">
          <Link to={`/patients/${p.id}/shap`} className="rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-200 hover:bg-slate-800">View SHAP</Link>
          <Link to={`/patients/${p.id}/reports`} className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-semibold text-white hover:bg-blue-500">AI report</Link>
          <Link to={`/replay/${p.id}`} className="rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-200 hover:bg-slate-800">Start replay</Link>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {/* A. Profile */}
        <Panel title="Patient profile">
          <div className="grid grid-cols-2 gap-4">
            <Field label="Patient ID" value={p.patient_code} />
            <Field label="Age" value={p.age} />
            <Field label="Gender" value={genderLabel(p.gender)} />
            <Field label="ICU unit" value={p.icu_unit} />
            <Field label="ICU admission"
              value={p.icu_admission_time ? new Date(p.icu_admission_time).toLocaleString() : null} />
          </div>
        </Panel>

        {/* B. Current risk */}
        <Panel title="Current sepsis risk" className="lg:col-span-2">
          {!latest ? <Empty title="No predictions for this patient" /> : (
            <div className="flex flex-wrap items-center gap-8">
              <div>
                <p className="text-5xl font-bold text-white">{pct(latest.risk_probability)}</p>
                <div className="mt-2"><RiskBadge probability={latest.risk_probability} threshold={threshold} /></div>
              </div>
              <div className="grid grid-cols-3 gap-6">
                <Field label="Threshold" value={threshold.toFixed(2)} />
                <Field label="Predicted label" value={latest.predicted_label === 1 ? "Positive" : "Negative"} />
                <Field label="Prediction hour" value={latest.hour} />
              </div>
              <p className="max-w-md text-xs text-slate-500">
                Research model output, not a diagnosis. On the test set, most positive alerts at this
                threshold were false positives (precision about 8%).
              </p>
            </div>
          )}
        </Panel>
      </div>

      {/* D. Risk history */}
      <Panel title="Risk history (model probability by hour)">
        {history.length === 0 ? <Empty title="No prediction history" /> : (
          <div className="h-72">
            <ResponsiveContainer>
              <LineChart data={history.map((h) => ({ hour: h.hour, risk: h.risk_probability }))}>
                <CartesianGrid stroke="#1e293b" vertical={false} />
                <XAxis dataKey="hour" stroke="#64748b" fontSize={12} />
                <YAxis stroke="#64748b" fontSize={12} domain={[0, 1]} />
                <Tooltip contentStyle={tip} formatter={(v) => v.toFixed(4)} />
                <ReferenceLine y={threshold} stroke="#ef4444" strokeDasharray="4 4"
                  label={{ value: `threshold ${threshold.toFixed(2)}`, fill: "#ef4444", fontSize: 11 }} />
                <Line type="monotone" dataKey="risk" name="Risk" stroke="#3b82f6" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </Panel>

      {/* C. Vital trends */}
      <Panel title="Vital trends">
        {observations.length === 0 ? (
          <Empty title="No vital signs stored for this patient">
            The imported prediction file has no vitals. They appear here once observations are
            submitted through the API (or the Add Patient form in Phase 8B).
          </Empty>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {VITALS.map((v) => (
              <div key={v.key} className="rounded-lg border border-slate-800 bg-slate-950 p-3">
                <p className="text-xs text-slate-400">{v.label} ({v.unit})</p>
                <div className="h-28">
                  <ResponsiveContainer>
                    <LineChart data={observations}>
                      <XAxis dataKey="observation_hour" hide />
                      <YAxis domain={["auto", "auto"]} hide />
                      <Tooltip contentStyle={tip} labelFormatter={(h) => `Hour ${h}`} />
                      <Line type="monotone" dataKey={v.key} stroke="#22c55e" strokeWidth={2} dot={false} connectNulls />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}