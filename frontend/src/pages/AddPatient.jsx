import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2, Download, FlaskConical, Loader2, Plus, Trash2, Upload } from "lucide-react";
import RiskLineChart from "../components/RiskLineChart";
import {
  addObservations, createPatient, errorText, getPatient, getPredictions, listObservations, runPredictions,
} from "../services/workspaceService";
import { TEMPLATE_CSV, VITALS, demoRows, parseVitalsCsv } from "../utils/vitals";

const STEPS = ["Patient profile", "Hourly observations", "Risk prediction"];
const input = "w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-blue-500";
const btn = "rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-50";
const UNITS = ["MICU", "SICU", "Other / unknown"];

function Field({ label, hint, children }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block text-slate-300">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  );
}

export default function AddPatient() {
  const [params] = useSearchParams();
  const resume = params.get("patient");

  const [step, setStep] = useState(0);
  const [patient, setPatient] = useState(null);                 // { id, patient_code }
  const [profile, setProfile] = useState({ code: "", age: "", gender: "", unit: "MICU", admitted: "" });
  const [pending, setPending] = useState([]);                   // rows not saved yet
  const [csvText, setCsvText] = useState("");
  const [saved, setSaved] = useState([]);                       // rows already stored
  const [oneHour, setOneHour] = useState({});
  const [result, setResult] = useState(null);
  const [chart, setChart] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const fileRef = useRef(null);

  const nextHour = Math.max(-1, ...saved.map((r) => r.hour), ...pending.map((r) => r.hour)) + 1;

  const loadSaved = async (id) => setSaved((await listObservations(id)).data);

  useEffect(() => {                                              // /patients/new?patient=ID resumes a live patient
    if (!resume) return;
    getPatient(resume).then(async (r) => {
      if (r.data.source !== "live") { setError("Only patients added on this page can be edited."); return; }
      setPatient({ id: r.data.id, patient_code: r.data.patient_code });
      await loadSaved(r.data.id);
      setStep(1);
    }).catch((e) => setError(errorText(e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resume]);

  const act = async (fn) => {
    setBusy(true); setError(null); setNotice(null);
    try { await fn(); } catch (e) { setError(errorText(e)); } finally { setBusy(false); }
  };

  const submitProfile = (e) => {
    e.preventDefault();
    act(async () => {
      if (profile.gender === "") throw new Error("Choose the patient's gender.");
      const body = {
        patient_code: profile.code.trim() || null, age: Number(profile.age), gender: Number(profile.gender),
        icu_unit: profile.unit === "Other / unknown" ? null : profile.unit,
        icu_admission_time: profile.admitted ? new Date(profile.admitted).toISOString() : null,
      };
      const r = await createPatient(body);
      setPatient(r.data); setSaved([]); setPending([]); setStep(1);
    });
  };

  const loadCsv = (text) => {
    const { rows, errors } = parseVitalsCsv(text);
    if (errors.length) { setError(errors.slice(0, 5).join(" ")); return; }
    setError(null); setPending(rows.sort((a, b) => a.hour - b.hour));
    setNotice(`${rows.length} row(s) ready to save.`);
  };

  const onFile = async (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const text = await f.text();
    setCsvText(text); loadCsv(text); e.target.value = "";
  };

  const addOneHour = () => {
    const row = { hour: oneHour.hour === undefined || oneHour.hour === "" ? nextHour : Number(oneHour.hour) };
    VITALS.forEach((v) => { row[v] = oneHour[v] === undefined || oneHour[v] === "" ? null : Number(oneHour[v]); });
    if (!Number.isInteger(row.hour) || row.hour < 0) { setError("Hour must be a whole number, 0 or more."); return; }
    if ([...saved, ...pending].some((r) => r.hour === row.hour)) { setError(`Hour ${row.hour} already exists.`); return; }
    setError(null); setPending((p) => [...p, row].sort((a, b) => a.hour - b.hour)); setOneHour({});
  };

  const saveRows = () => act(async () => {
    const r = await addObservations(patient.id, pending);
    setNotice(`Saved ${r.data.inserted} hour(s). ${r.data.total_observations} stored in total (hours ${r.data.first_hour}-${r.data.last_hour}).`);
    setPending([]); setCsvText(""); await loadSaved(patient.id);
  });

  const predict = () => act(async () => {
    const r = await runPredictions(patient.id);
    setResult(r.data);
    setChart((await getPredictions(patient.id)).data);
    setStep(2);
  });

  const reset = () => {
    setStep(0); setPatient(null); setProfile({ code: "", age: "", gender: "", unit: "MICU", admitted: "" });
    setPending([]); setSaved([]); setResult(null); setChart(null); setError(null); setNotice(null); setCsvText("");
  };

  const downloadTemplate = () => {
    const url = URL.createObjectURL(new Blob([TEMPLATE_CSV], { type: "text/csv" }));
    const a = document.createElement("a");
    a.href = url; a.download = "sepsiswatch_observations_template.csv"; a.click(); URL.revokeObjectURL(url);
  };

  const latest = result?.latest;

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-white">Add patient</h1>
        <p className="mt-1 text-sm text-slate-400">
          Create a patient, enter hourly vital signs, and run the LSTM model. Output supports clinical review and is not a diagnosis.
        </p>
      </div>

      <ol className="flex flex-wrap gap-2 text-sm">
        {STEPS.map((s, i) => {
          const reachable = i === 0 ? !patient : !!patient && (i < 2 || !!result || step === 2);
          return (
            <li key={s}>
              <button disabled={!reachable && i !== step} onClick={() => reachable && setStep(i)}
                className={`rounded-full px-4 py-1.5 ${i === step ? "bg-blue-600 text-white" : i < step ? "bg-emerald-500/15 text-emerald-300" : "bg-slate-800 text-slate-400"}`}>
                {i + 1}. {s}
              </button>
            </li>
          );
        })}
      </ol>

      {patient && (
        <div className="rounded-lg border border-slate-800 bg-slate-900 px-4 py-2 text-sm text-slate-300">
          Patient <b className="text-white">{patient.patient_code}</b> · {saved.length} hour(s) stored
        </div>
      )}
      {error && <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{error}</div>}
      {notice && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-200">{notice}</div>}

      {step === 0 && (
        <form onSubmit={submitProfile} className="grid gap-4 rounded-xl border border-slate-800 bg-slate-900 p-5 sm:grid-cols-2">
          <Field label="Patient code (optional)" hint="Letters, digits, - or _. Leave empty to get one automatically. Do not use real names or hospital numbers in this prototype.">
            <input className={input} value={profile.code} onChange={(e) => setProfile({ ...profile, code: e.target.value })} placeholder="e.g. ICU-0042" />
          </Field>
          <Field label="Age (years)">
            <input className={input} type="number" min="0" max="120" step="0.1" required value={profile.age}
              onChange={(e) => setProfile({ ...profile, age: e.target.value })} />
          </Field>
          <Field label="Gender" hint="Stored as 0/1 exactly as in the training data (0 = female, 1 = male in the PhysioNet coding).">
            <select className={input} required value={profile.gender} onChange={(e) => setProfile({ ...profile, gender: e.target.value })}>
              <option value="">Select…</option><option value="0">Female (0)</option><option value="1">Male (1)</option>
            </select>
          </Field>
          <Field label="ICU unit">
            <select className={input} value={profile.unit} onChange={(e) => setProfile({ ...profile, unit: e.target.value })}>
              {UNITS.map((u) => <option key={u}>{u}</option>)}
            </select>
          </Field>
          <Field label="ICU admission time (optional)" hint="Only for your records. The model uses hours since admission, not clock time.">
            <input className={input} type="datetime-local" value={profile.admitted} onChange={(e) => setProfile({ ...profile, admitted: e.target.value })} />
          </Field>
          <div className="flex items-end justify-end">
            <button disabled={busy} className={`${btn} bg-blue-600 text-white hover:bg-blue-500`}>
              {busy ? "Creating…" : "Create patient and continue"}
            </button>
          </div>
        </form>
      )}

      {step === 1 && patient && (
        <div className="space-y-4">
          <section className="space-y-3 rounded-xl border border-slate-800 bg-slate-900 p-5">
            <h2 className="font-semibold text-white">Enter hourly observations</h2>
            <p className="text-sm text-slate-400">
              <b>Hour</b> is hours since ICU admission (0, 1, 2 …). The model needs <b>24 consecutive hours</b> before its first
              prediction. Leave a vital blank if it was not measured. Saved hours cannot be changed.
            </p>
            <div className="flex flex-wrap gap-2">
              <button onClick={() => { setPending(demoRows(30)); setNotice("30 hours of SYNTHETIC demo data loaded. This is not a real patient."); setError(null); }}
                className={`${btn} flex items-center gap-2 border border-slate-700 text-slate-200 hover:bg-slate-800`}>
                <FlaskConical className="h-4 w-4" /> Fill with synthetic demo data
              </button>
              <button onClick={() => fileRef.current?.click()} className={`${btn} flex items-center gap-2 border border-slate-700 text-slate-200 hover:bg-slate-800`}>
                <Upload className="h-4 w-4" /> Upload CSV
              </button>
              <input ref={fileRef} type="file" accept=".csv,.txt,text/csv" className="hidden" onChange={onFile} />
              <button onClick={downloadTemplate} className={`${btn} flex items-center gap-2 border border-slate-700 text-slate-200 hover:bg-slate-800`}>
                <Download className="h-4 w-4" /> CSV template
              </button>
            </div>
            <textarea className={`${input} h-28 font-mono text-xs`} value={csvText} onChange={(e) => setCsvText(e.target.value)}
              placeholder={"Or paste CSV here:\nHour,HR,O2Sat,Temp,SBP,MAP,DBP,Resp\n0,82,97,36.9,121,80,62,16"} />
            <button onClick={() => loadCsv(csvText)} disabled={!csvText.trim()} className={`${btn} border border-slate-700 text-slate-200 hover:bg-slate-800`}>
              Read pasted CSV
            </button>

            <div className="rounded-lg border border-slate-800 p-3">
              <h3 className="mb-2 text-xs font-semibold uppercase text-slate-400">Add one hour</h3>
              <div className="grid grid-cols-4 gap-2 sm:grid-cols-8">
                <input className={input} placeholder={`Hour (${nextHour})`} value={oneHour.hour ?? ""} onChange={(e) => setOneHour({ ...oneHour, hour: e.target.value })} />
                {VITALS.map((v) => (
                  <input key={v} className={input} placeholder={v} value={oneHour[v] ?? ""} onChange={(e) => setOneHour({ ...oneHour, [v]: e.target.value })} />
                ))}
              </div>
              <button onClick={addOneHour} className={`${btn} mt-2 flex items-center gap-2 border border-slate-700 text-slate-200 hover:bg-slate-800`}>
                <Plus className="h-4 w-4" /> Add to list
              </button>
            </div>
          </section>

          {pending.length > 0 && (
            <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="font-semibold text-white">Ready to save: {pending.length} hour(s)</h3>
                <button onClick={saveRows} disabled={busy} className={`${btn} bg-blue-600 text-white hover:bg-blue-500`}>
                  {busy ? "Saving…" : `Save ${pending.length} hour(s)`}
                </button>
              </div>
              <ObsTable rows={pending} onRemove={(h) => setPending((p) => p.filter((r) => r.hour !== h))} />
            </section>
          )}

          {saved.length > 0 && (
            <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-semibold text-white">Stored: {saved.length} hour(s)</h3>
                <button onClick={predict} disabled={busy} className={`${btn} flex items-center gap-2 bg-emerald-600 text-white hover:bg-emerald-500`}>
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : null} Run risk prediction
                </button>
              </div>
              <ObsTable rows={saved} />
            </section>
          )}
        </div>
      )}

      {step === 2 && patient && result && (
        <section className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-5">
          <h2 className="flex items-center gap-2 font-semibold text-white">
            <CheckCircle2 className="h-5 w-5 text-emerald-400" /> Risk prediction
          </h2>
          <p className="text-sm text-slate-300">{result.message}</p>
          {latest ? (
            <div className="flex flex-wrap items-end gap-x-10 gap-y-3">
              <div>
                <div className="text-4xl font-bold text-white">{(latest.risk_probability * 100).toFixed(1)}%</div>
                <span className={`mt-1 inline-block rounded-full px-3 py-0.5 text-xs font-medium ${latest.above_threshold ? "bg-orange-500/15 text-orange-300" : "bg-emerald-500/15 text-emerald-300"}`}>
                  {latest.above_threshold ? "Above threshold" : "Below threshold"}
                </span>
              </div>
              <div className="text-sm text-slate-300">
                <div>Latest prediction hour: <b>{latest.hour}</b></div>
                <div>Threshold: <b>{latest.threshold}</b></div>
                <div className="text-xs text-slate-500">{result.total_predictions} prediction(s) stored</div>
              </div>
            </div>
          ) : (
            <p className="text-sm text-amber-300">No prediction yet. Add more consecutive hourly observations.</p>
          )}
          {chart?.points?.length > 0 && <RiskLineChart points={chart.points} threshold={chart.threshold} />}
          <p className="text-xs text-slate-500">
            Research model output for clinical review, not a diagnosis. Precision at this threshold was about 8% on the test set, so many alerts are false positives.
          </p>
          <div className="flex flex-wrap gap-2">
            {latest && <Link to={`/reports?patient=${patient.id}&hour=${latest.hour}`} className={`${btn} bg-blue-600 text-white hover:bg-blue-500`}>Generate AI report</Link>}
            {latest && <Link to={`/replay?patient=${patient.id}`} className={`${btn} border border-slate-700 text-slate-200 hover:bg-slate-800`}>Replay this patient</Link>}
            <button onClick={() => setStep(1)} className={`${btn} border border-slate-700 text-slate-200 hover:bg-slate-800`}>Add more hours</button>
            <button onClick={reset} className={`${btn} border border-slate-700 text-slate-200 hover:bg-slate-800`}>Add another patient</button>
          </div>
        </section>
      )}
    </div>
  );
}

function ObsTable({ rows, onRemove }) {
  return (
    <div className="max-h-72 overflow-auto">
      <table className="w-full text-left text-xs">
        <thead className="sticky top-0 bg-slate-900 text-slate-500">
          <tr><th className="py-1 pr-3">Hour</th>{VITALS.map((v) => <th key={v} className="py-1 pr-3">{v}</th>)}{onRemove && <th />}</tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.hour} className="border-t border-slate-800 text-slate-300">
              <td className="py-1 pr-3 font-medium">{r.hour}</td>
              {VITALS.map((v) => <td key={v} className="py-1 pr-3">{r[v] ?? <span className="text-slate-600">–</span>}</td>)}
              {onRemove && <td><button onClick={() => onRemove(r.hour)} aria-label={`Remove hour ${r.hour}`}><Trash2 className="h-3.5 w-3.5 text-slate-500 hover:text-red-400" /></button></td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}