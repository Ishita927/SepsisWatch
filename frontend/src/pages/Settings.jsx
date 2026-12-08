import { useEffect, useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import usePrefs from "../hooks/usePrefs";
import { changePassword, errorText, getOverview, updateProfile } from "../services/workspaceService";

const input = "w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-blue-500";
const btn = "rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-50";

function Card({ title, children }) {
  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
      <h2 className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-400">{title}</h2>
      {children}
    </section>
  );
}
const Row = ({ k, children }) => (
  <div className="flex items-center justify-between gap-4 border-t border-slate-800 py-2 text-sm first:border-0">
    <span className="text-slate-400">{k}</span><span className="text-right text-slate-100">{children}</span>
  </div>
);
const Flag = ({ ok, yes = "OK", no = "Missing" }) => (
  <span className={`inline-flex items-center gap-1 ${ok ? "text-emerald-300" : "text-red-300"}`}>
    {ok ? <CheckCircle2 className="h-4 w-4" /> : <XCircle className="h-4 w-4" />}{ok ? yes : no}
  </span>
);

export default function Settings() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [name, setName] = useState("");
  const [nameMsg, setNameMsg] = useState(null);
  const [pw, setPw] = useState({ current: "", next: "", again: "" });
  const [pwMsg, setPwMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const [prefs, setPrefs] = usePrefs();

  useEffect(() => {
    getOverview().then((r) => { setData(r.data); setName(r.data.user.full_name || ""); })
      .catch((e) => setError(errorText(e)));
  }, []);

  const saveName = async (e) => {
    e.preventDefault(); setNameMsg(null);
    try { const r = await updateProfile(name); setNameMsg({ ok: true, text: `Saved as "${r.data.full_name}". The sidebar updates the next time you sign in.` }); }
    catch (err) { setNameMsg({ ok: false, text: errorText(err) }); }
  };

  const savePw = async (e) => {
    e.preventDefault(); setPwMsg(null);
    if (pw.next.length < 8) return setPwMsg({ ok: false, text: "The new password needs at least 8 characters." });
    if (pw.next !== pw.again) return setPwMsg({ ok: false, text: "The two new passwords do not match." });
    setBusy(true);
    try { await changePassword(pw.current, pw.next); setPwMsg({ ok: true, text: "Password changed." }); setPw({ current: "", next: "", again: "" }); }
    catch (err) { setPwMsg({ ok: false, text: errorText(err) }); }
    finally { setBusy(false); }
  };

  if (error) return <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200">{error}</div>;
  if (!data) return <p className="text-sm text-slate-400">Loading…</p>;
  const { user, model, ai, data: d } = data;
  const Msg = ({ m }) => m && <p className={`mt-2 text-sm ${m.ok ? "text-emerald-300" : "text-red-300"}`}>{m.text}</p>;

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <h1 className="text-2xl font-bold text-white">Settings</h1>

      <Card title="Profile">
        <Row k="Email">{user.email}</Row>
        <Row k="Role"><span className="capitalize">{user.role}</span></Row>
        <form onSubmit={saveName} className="mt-3 flex flex-wrap items-end gap-2">
          <label className="min-w-[14rem] flex-1 text-sm"><span className="mb-1 block text-slate-300">Display name</span>
            <input className={input} value={name} onChange={(e) => setName(e.target.value)} required maxLength={255} /></label>
          <button className={`${btn} bg-blue-600 text-white hover:bg-blue-500`}>Save name</button>
        </form>
        <Msg m={nameMsg} />
      </Card>

      <Card title="Security">
        <form onSubmit={savePw} className="grid gap-3 sm:grid-cols-3">
          {[["current", "Current password", "current-password"], ["next", "New password (8+ characters)", "new-password"], ["again", "Repeat new password", "new-password"]].map(([k, label, ac]) => (
            <label key={k} className="text-sm"><span className="mb-1 block text-slate-300">{label}</span>
              <input className={input} type="password" autoComplete={ac} required value={pw[k]} onChange={(e) => setPw({ ...pw, [k]: e.target.value })} /></label>
          ))}
          <div className="sm:col-span-3"><button disabled={busy} className={`${btn} bg-blue-600 text-white hover:bg-blue-500`}>{busy ? "Saving…" : "Change password"}</button></div>
        </form>
        <Msg m={pwMsg} />
      </Card>

      <Card title="Prediction model (read-only)">
        <Row k="Model version">{model.version}</Row>
        <Row k="Alert threshold">{model.threshold}</Row>
        <Row k="Input window">{model.lookback_hours} consecutive hours</Row>
        {Object.entries(model.files).map(([k, ok]) => <Row key={k} k={`File: ${k}`}><Flag ok={ok} yes="Found" /></Row>)}
        <p className="mt-3 text-xs text-slate-500">
          The threshold is fixed with the model version. Changing it needs re-validation of precision and recall, so it cannot be edited here.
        </p>
      </Card>

      <Card title="AI reports">
        <Row k="Gemini API key"><Flag ok={ai.gemini_configured} yes="Configured" no="Not set" /></Row>
        <Row k="Gemini model">{ai.gemini_model}</Row>
        <Row k="Reports generated">{ai.reports_completed}</Row>
        {!ai.gemini_configured && <p className="mt-2 text-xs text-amber-300">Add GEMINI_API_KEY to the backend .env file and restart the backend. The key is never shown or stored in the browser.</p>}
      </Card>

      <Card title="Data in this system">
        <Row k="Patients">{d.patients_total} <span className="text-slate-500">({d.patients_live} added here)</span></Row>
        <Row k="Stored predictions">{d.predictions}</Row>
        <Row k="Hourly observation rows">{d.observation_rows}</Row>
      </Card>

      <Card title="Preferences (saved in this browser only)">
        <Row k="Default replay speed">
          <select className={`${input} w-28`} value={prefs.replaySpeed} onChange={(e) => setPrefs({ replaySpeed: Number(e.target.value) })}>
            {[0.5, 1, 2, 4].map((v) => <option key={v} value={v}>{v}x</option>)}
          </select>
        </Row>
        <Row k="Show threshold line on charts">
          <input type="checkbox" className="h-4 w-4" checked={prefs.showThreshold} onChange={(e) => setPrefs({ showThreshold: e.target.checked })} />
        </Row>
      </Card>

      <Card title="About">
        <p className="text-sm text-slate-300">
          SepsisWatch is a research prototype. Model output and AI-generated reports support clinical review and are not a diagnosis.
          Use only synthetic or de-identified data.
        </p>
      </Card>
    </div>
  );
}