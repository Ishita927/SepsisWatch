// import { useEffect, useRef, useState } from 'react'
// import RiskChart from '../components/RiskChart'
// import SHAPChart from '../components/SHAPChart'
// import {
//   listPatients, listPatientsWithExplanations, getStoredExplanation,
// } from '../services/patientService'
// import {
//   startReplay, pauseReplay, resumeReplay, nextReplay, previousReplay, getReplayHistory,
// } from '../services/replayService'

// export default function HistoricalReplay() {
//   const [search, setSearch] = useState('')
//   const [patients, setPatients] = useState([])
//   const [withShap, setWithShap] = useState([])
//   const [session, setSession] = useState(null)
//   const [history, setHistory] = useState(null)
//   const [explanation, setExplanation] = useState(null)
//   const [playing, setPlaying] = useState(false)
//   const [speed, setSpeed] = useState(1)
//   const [error, setError] = useState(null)
//   const busy = useRef(false)
//   const sid = session?.session_id

//   useEffect(() => {
//     listPatientsWithExplanations().then(setWithShap).catch(() => {})
//   }, [])

//   useEffect(() => {
//     const t = setTimeout(() => {
//       listPatients({ search: search || undefined, limit: 20 }).then(setPatients)
//         .catch(() => setError('Could not load patients'))
//     }, 300)
//     return () => clearTimeout(t)
//   }, [search])

//   // Timer-driven playback: the browser asks the server for the next stored prediction.
//   useEffect(() => {
//     if (!playing || !sid) return
//     const timer = setInterval(async () => {
//       if (busy.current) return
//       busy.current = true
//       try {
//         const s = await nextReplay(sid)
//         setSession(s)
//         if (s.at_end) setPlaying(false)
//       } catch {
//         setPlaying(false)
//       } finally {
//         busy.current = false
//       }
//     }, 1000 / speed)
//     return () => clearInterval(timer)
//   }, [playing, sid, speed])

//   // Whenever the replay position changes, refresh the history and any stored explanation.
//   useEffect(() => {
//     if (!session) return
//     let cancelled = false
//     getReplayHistory(session.session_id).then(h => { if (!cancelled) setHistory(h) })
//     if (session.explanation_available) {
//       getStoredExplanation(session.patient_id, session.current_hour)
//         .then(e => { if (!cancelled) setExplanation(e) })
//         .catch(() => { if (!cancelled) setExplanation(null) })
//     } else {
//       setExplanation(null)
//     }
//     return () => { cancelled = true }
//   }, [sid, session?.current_hour])

//   const act = async fn => {
//     if (busy.current) return
//     busy.current = true
//     setError(null)
//     try { await fn() }
//     catch (e) { setError(e.response?.data?.detail || 'Request failed') }
//     finally { busy.current = false }
//   }

//   const start = patientId => act(async () => {
//     setHistory(null)
//     setSession(await startReplay(patientId, speed))
//     setPlaying(true)
//   })
//   const pause = () => act(async () => { setSession(await pauseReplay(sid)); setPlaying(false) })
//   const resume = () => act(async () => { setSession(await resumeReplay(sid)); setPlaying(true) })
//   const step = fn => act(async () => {
//     setPlaying(false)
//     if (session.status === 'running') await pauseReplay(sid)
//     setSession(await fn(sid))
//   })

//   const cur = session?.current_prediction

//   return (
//     <div className="min-h-screen bg-slate-900 text-slate-100 p-6 space-y-6">
//       <h1 className="text-2xl font-bold">Historical replay</h1>

//       {/* Patient selection */}
//       <section className="rounded-lg bg-slate-800 p-4 space-y-3">
//         {withShap.length > 0 && (
//           <div>
//             <div className="text-xs text-slate-400 mb-1">
//               Patients with a stored SHAP explanation (shown at that hour during replay):
//             </div>
//             <div className="flex flex-wrap gap-2">
//               {withShap.map(p => (
//                 <button key={`${p.patient_id}-${p.prediction_hour}`}
//                         onClick={() => start(p.patient_id)}
//                         className="rounded border border-slate-600 px-3 py-1 text-sm hover:bg-slate-700">
//                   {p.patient_code} · SHAP at hour {p.prediction_hour}
//                 </button>
//               ))}
//             </div>
//           </div>
//         )}
//         <div>
//           <input value={search} onChange={e => setSearch(e.target.value)}
//                  placeholder="Search patient code, e.g. H-00030"
//                  className="w-full rounded bg-slate-900 border border-slate-600 px-3 py-2 text-sm" />
//           <div className="mt-2 grid gap-1 sm:grid-cols-2">
//             {patients.filter(p => p.n_predictions > 0).map(p => (
//               <button key={p.id} onClick={() => start(p.id)}
//                       className="text-left rounded px-3 py-1.5 text-sm hover:bg-slate-700">
//                 {p.patient_code}
//                 <span className="text-slate-400"> · {p.n_predictions} predictions · hours {p.first_hour}–{p.last_hour}</span>
//               </button>
//             ))}
//           </div>
//         </div>
//       </section>

//       {error && <p className="text-amber-400">{error}</p>}

//       {session && cur && (
//         <>
//           <section className="rounded-lg bg-slate-800 p-4 space-y-2">
//             <div className="flex items-center justify-between">
//               <div className="text-sm text-slate-300">Patient {session.patient_code}</div>
//               <span className="rounded-full bg-blue-950 text-blue-400 text-xs px-3 py-1">
//                 Historical data · {session.status}
//               </span>
//             </div>
//             <div className="text-3xl font-bold">Hour {session.current_hour}</div>
//             <div className="text-xs text-slate-400">
//               Prediction {session.position} of {session.total} · model {session.model_version}
//             </div>
//             <div className="flex flex-wrap items-baseline gap-x-6 gap-y-1">
//               <div>Risk probability: <b className="text-xl">{(cur.risk_probability * 100).toFixed(1)}%</b></div>
//               <div className="text-sm text-slate-300">
//                 threshold {(cur.threshold * 100).toFixed(0)}% ·{' '}
//                 <b className={cur.above_threshold ? 'text-amber-400' : 'text-emerald-400'}>
//                   {cur.above_threshold ? 'above threshold' : 'below threshold'}
//                 </b>
//               </div>
//             </div>
//             <p className="text-xs text-slate-500">
//               Model output for clinician review; not a diagnosis. Precision at this threshold is low,
//               so many alerts are false positives.
//             </p>
//           </section>

//           <section className="rounded-lg bg-slate-800 p-4">
//             <h2 className="font-semibold mb-2">Risk history (stored predictions up to this hour)</h2>
//             {history && (
//               <RiskChart points={history.points} threshold={history.threshold}
//                          currentHour={session.current_hour}
//                          firstHour={session.first_hour} lastHour={session.last_hour} />
//             )}
//             <div className="mt-3 flex flex-wrap items-center gap-2">
//               <button onClick={() => step(previousReplay)}
//                       className="rounded bg-slate-700 px-3 py-1 text-sm hover:bg-slate-600">Previous</button>
//               {playing
//                 ? <button onClick={pause} className="rounded bg-emerald-900 text-emerald-300 px-3 py-1 text-sm">Pause</button>
//                 : <button onClick={resume} disabled={session.at_end}
//                           className="rounded bg-emerald-900 text-emerald-300 px-3 py-1 text-sm disabled:opacity-40">Play</button>}
//               <button onClick={() => step(nextReplay)} disabled={session.at_end}
//                       className="rounded bg-slate-700 px-3 py-1 text-sm hover:bg-slate-600 disabled:opacity-40">Next</button>
//               <button onClick={() => start(session.patient_id)}
//                       className="rounded bg-slate-700 px-3 py-1 text-sm hover:bg-slate-600">Restart</button>
//               <label className="ml-2 text-sm text-slate-300">
//                 Speed{' '}
//                 <select value={speed} onChange={e => setSpeed(Number(e.target.value))}
//                         className="rounded bg-slate-900 border border-slate-600 px-2 py-1">
//                   {[0.5, 1, 2, 4].map(v => <option key={v} value={v}>{v}x</option>)}
//                 </select>
//               </label>
//               {session.status === 'completed' && <span className="text-sm text-slate-400">Replay complete</span>}
//             </div>
//             <p className="text-xs text-slate-500 mt-2">
//               Breaks in the line are hours with no stored prediction; nothing is filled in.
//               Vital-sign charts need the raw hourly observation dataset.
//             </p>
//           </section>

//           <section className="rounded-lg bg-slate-800 p-4">
//             <h2 className="font-semibold mb-2">Explanation for hour {session.current_hour}</h2>
//             {explanation ? (
//               <>
//                 <SHAPChart features={explanation.features} />
//                 <p className="text-xs text-slate-400 mt-2">
//                   Signed SHAP values summed over the 24 hours before this prediction. They describe the
//                   model's behaviour, not clinical cause.
//                 </p>
//               </>
//             ) : (
//               <p className="text-sm text-slate-400">
//                 No detailed SHAP explanation is stored for this prediction hour. It has not been
//                 calculated yet.
//               </p>
//             )}
//           </section>

//           <section className="rounded-lg bg-slate-800 p-4">
//             <h2 className="font-semibold mb-1">AI report</h2>
//             <p className="text-sm text-slate-400">
//               {session.report_available ? 'A report exists for this prediction.' : 'No report has been generated for this prediction.'}
//             </p>
//           </section>
//         </>
//       )}
//     </div>
//   )
// }

import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Pause, Play, RotateCcw, SkipBack, SkipForward } from "lucide-react";
import RiskLineChart from "../components/RiskLineChart";
import usePrefs from "../hooks/usePrefs";
import { errorText, listPatients, replayAction, replayStart } from "../services/workspaceService";

const btn = "flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-200 hover:bg-slate-800 disabled:opacity-40";

export default function HistoricalReplay() {
  const [params] = useSearchParams();
  const [prefs, setPrefs] = usePrefs();
  const [search, setSearch] = useState("");
  const [source, setSource] = useState("");
  const [patients, setPatients] = useState([]);
  const [session, setSession] = useState(null);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(prefs.replaySpeed);
  const [error, setError] = useState(null);
  const busy = useRef(false);
  const sid = session?.session_id;

  useEffect(() => {
    const t = setTimeout(() => {
      listPatients({ search: search || undefined, source: source || undefined, with_predictions: true, limit: 24 })
        .then((r) => setPatients(r.data)).catch((e) => setError(errorText(e)));
    }, 300);
    return () => clearTimeout(t);
  }, [search, source]);

  const guarded = async (fn) => {
    if (busy.current) return;
    busy.current = true; setError(null);
    try { await fn(); } catch (e) { setError(errorText(e)); setPlaying(false); } finally { busy.current = false; }
  };

  const start = (patientId) => guarded(async () => {
    const s = (await replayStart(patientId, speed)).data;
    setSession(s); setPlaying(!s.at_end);
  });

  useEffect(() => {                                              // /replay?patient=ID starts straight away
    const id = params.get("patient");
    if (id) start(Number(id));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {                                              // timer-driven playback: ask the server for the next stored prediction
    if (!playing || !sid) return undefined;
    const timer = setInterval(async () => {
      if (busy.current) return;
      busy.current = true;
      try {
        const s = (await replayAction(sid, "next")).data;
        setSession(s);
        if (s.at_end) setPlaying(false);
      } catch { setPlaying(false); } finally { busy.current = false; }
    }, 1000 / speed);
    return () => clearInterval(timer);
  }, [playing, sid, speed]);

  const step = (action) => guarded(async () => {
    setPlaying(false);
    if (session.status === "running") await replayAction(sid, "pause");
    setSession((await replayAction(sid, action)).data);
  });
  const pause = () => guarded(async () => { setSession((await replayAction(sid, "pause")).data); setPlaying(false); });
  const resume = () => guarded(async () => { const s = (await replayAction(sid, "resume")).data; setSession(s); setPlaying(true); });

  const cur = session?.current;

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-white">Historical replay</h1>
        <p className="mt-1 text-sm text-slate-400">
          Replays a patient's <b>stored</b> model predictions hour by hour. Nothing is generated or filled in, and the real outcome is never shown.
        </p>
      </div>

      <section className="space-y-3 rounded-xl border border-slate-800 bg-slate-900 p-5">
        <div className="flex flex-wrap gap-2">
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search patient code or dataset id (e.g. H-13924 or 13924)"
            className="min-w-[16rem] flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 outline-none focus:border-blue-500" />
          <select value={source} onChange={(e) => setSource(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100">
            <option value="">All patients</option><option value="historical">Research data</option><option value="live">Added here</option>
          </select>
        </div>
        <div className="grid gap-1 sm:grid-cols-2">
          {patients.map((p) => (
            <button key={p.id} onClick={() => start(p.id)} className="rounded px-3 py-1.5 text-left text-sm hover:bg-slate-800">
              <span className="font-medium text-slate-100">{p.patient_code}</span>
              <span className="text-slate-500"> · {p.n_predictions} predictions · hours {p.first_hour}–{p.last_hour}</span>
            </button>
          ))}
          {patients.length === 0 && <p className="text-sm text-slate-500">No patient with stored predictions matches.</p>}
        </div>
      </section>

      {error && <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{error}</div>}

      {session && cur && (
        <>
          <section className="space-y-2 rounded-xl border border-slate-800 bg-slate-900 p-5">
            <div className="flex items-center justify-between">
              <div className="text-sm text-slate-300">Patient {session.patient_code}</div>
              <span className="rounded-full bg-blue-950 px-3 py-1 text-xs text-blue-300">Stored data · {session.status}</span>
            </div>
            <div className="text-3xl font-bold text-white">Hour {session.current_hour}</div>
            <div className="text-xs text-slate-400">Prediction {session.position} of {session.total} · model {session.model_version}</div>
            <div className="flex flex-wrap items-baseline gap-x-6 gap-y-1">
              <div className="text-slate-200">Model risk: <b className="text-xl text-white">{(cur.risk_probability * 100).toFixed(1)}%</b></div>
              <div className="text-sm text-slate-300">
                threshold {(cur.threshold * 100).toFixed(0)}% ·{" "}
                <b className={cur.above_threshold ? "text-amber-400" : "text-emerald-400"}>{cur.above_threshold ? "above threshold" : "below threshold"}</b>
              </div>
            </div>
            <p className="text-xs text-slate-500">Research model output for clinical review, not a diagnosis. Precision at this threshold was about 8% on the test set.</p>
          </section>

          <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
            <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Risk history up to this hour</h2>
            <RiskLineChart points={session.points} threshold={session.threshold} currentHour={session.current_hour}
              firstHour={session.first_hour} lastHour={session.last_hour} showThreshold={prefs.showThreshold} />
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <button className={btn} onClick={() => step("previous")}><SkipBack className="h-4 w-4" /> Previous</button>
              {playing
                ? <button className={btn} onClick={pause}><Pause className="h-4 w-4" /> Pause</button>
                : <button className={btn} onClick={resume} disabled={session.at_end || session.status === "stopped"}><Play className="h-4 w-4" /> Play</button>}
              <button className={btn} onClick={() => step("next")} disabled={session.at_end}><SkipForward className="h-4 w-4" /> Next</button>
              <button className={btn} onClick={() => start(session.patient_id)}><RotateCcw className="h-4 w-4" /> Restart</button>
              <label className="ml-2 text-sm text-slate-300">Speed{" "}
                <select value={speed} onChange={(e) => { setSpeed(Number(e.target.value)); setPrefs({ replaySpeed: Number(e.target.value) }); }}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1">
                  {[0.5, 1, 2, 4].map((v) => <option key={v} value={v}>{v}x</option>)}
                </select>
              </label>
              {session.status === "completed" && <span className="text-sm text-slate-400">Replay complete</span>}
            </div>
            <p className="mt-2 text-xs text-slate-500">Breaks in the line are hours with no stored prediction.</p>
          </section>

          <section className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-800 bg-slate-900 p-5 text-sm text-slate-300">
            <span>SHAP explanation: <b>{session.explanation_available ? "stored for this hour" : "not calculated"}</b></span>
            <span>· AI report: <b>{session.report_available ? "exists" : "not generated"}</b></span>
            <Link to={`/reports?patient=${session.patient_id}&hour=${session.current_hour}`}
              className="ml-auto rounded-lg bg-blue-600 px-4 py-2 font-semibold text-white hover:bg-blue-500">
              {session.report_available ? "Open AI report" : "Generate AI report"} for hour {session.current_hour}
            </Link>
          </section>
        </>
      )}
    </div>
  );
}