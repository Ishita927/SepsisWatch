// import { useEffect, useState } from "react";
// import { Link, useSearchParams } from "react-router-dom";
// import { Loader2, Sparkles } from "lucide-react";
// import ReportViewer from "../components/ReportViewer";
// import { generateReport, getReport, getReportForPrediction, listReports } from "../services/reportService";

// /** Open as:  /reports?dataset=13924&hour=43   (dataset Patient_ID)
//  *       or:  /reports?patient=5&hour=43       (internal patients.id)   */
// export default function Reports() {
//   const [params] = useSearchParams();
//   const dataset = params.get("dataset");
//   const patient = params.get("patient");
//   const hour = params.get("hour");
//   const ready = hour !== null && (dataset || patient);

//   const [data, setData] = useState(null);
//   const [past, setPast] = useState([]);
//   const [state, setState] = useState("idle"); // idle | loading | generating
//   const [error, setError] = useState(null);

//   const idParams = dataset ? { dataset_patient_id: Number(dataset) } : { patient_id: Number(patient) };

//   const refreshPast = () => listReports(idParams).then((r) => setPast(r.data)).catch(() => {});

//   useEffect(() => {
//     if (!ready) return;
//     let cancelled = false;
//     setData(null); setError(null); setState("loading");
//     getReportForPrediction({ ...idParams, prediction_hour: Number(hour) })
//       .then((r) => { if (!cancelled) setData(r.data); })
//       .catch((e) => {
//         if (cancelled || e.response?.status === 404) return;      // 404 = no report yet
//         setError(e.response?.data?.detail?.message || e.response?.data?.detail || e.message);
//       })
//       .finally(() => { if (!cancelled) setState("idle"); });
//     refreshPast();
//     return () => { cancelled = true; };
//     // eslint-disable-next-line react-hooks/exhaustive-deps
//   }, [dataset, patient, hour]);

//   const generate = async (regenerate) => {
//     setError(null); setState("generating");
//     try {
//       const r = await generateReport({ ...idParams, prediction_hour: Number(hour), regenerate });
//       setData(r.data);
//       refreshPast();
//     } catch (e) {
//       const d = e.response?.data?.detail;
//       setError(typeof d === "string" ? d : d?.message ? `${d.message}${d.issues?.length ? " — " + d.issues.join("; ") : ""}` : e.message);
//     } finally {
//       setState("idle");
//     }
//   };

//   const openPast = async (id) => {
//     setError(null);
//     try { setData((await getReport(id)).data); } catch (e) { setError(e.message); }
//   };

//   if (!ready) {
//     return (
//       <div className="rounded-xl border border-dashed border-slate-700 p-8 text-center">
//         <h1 className="text-lg font-semibold text-white">Agentic AI Reports</h1>
//         <p className="mt-2 text-sm text-slate-400">
//           Open a patient and press <b>AI report</b> to create a report for the hour you are viewing.
//         </p>
//         <Link to="/patients" className="mt-4 inline-block text-sm text-blue-300 underline">Go to patients</Link>
//       </div>
//     );
//   }

//   return (
//     <div className="mx-auto max-w-4xl space-y-4">
//       <div className="flex flex-wrap items-center justify-between gap-3">
//         <h1 className="text-2xl font-bold text-white">Agentic AI report</h1>
//         <div className="flex gap-2">
//           {data && (
//             <button disabled={state !== "idle"} onClick={() => generate(true)}
//               className="rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50">
//               Regenerate
//             </button>
//           )}
//           {!data && state !== "loading" && (
//             <button disabled={state !== "idle"} onClick={() => generate(false)}
//               className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-500 disabled:opacity-50">
//               {state === "generating" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
//               {state === "generating" ? "Generating…" : "Generate AI report"}
//             </button>
//           )}
//         </div>
//       </div>

//       {state === "generating" && (
//         <p className="text-sm text-slate-400">
//           Collecting evidence, asking Gemini, and checking the answer. This can take up to a minute.
//         </p>
//       )}
//       {error && (
//         <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{error}</div>
//       )}
//       {state === "loading" && <p className="text-sm text-slate-400">Loading…</p>}
//       {!data && state === "idle" && !error && (
//         <p className="text-sm text-slate-400">
//           No report exists yet for hour {hour}. Reports are created on demand.
//         </p>
//       )}

//       {data && <ReportViewer data={data} />}

//       {past.length > 0 && (
//         <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
//           <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Earlier reports for this patient</h3>
//           <ul className="space-y-1 text-sm">
//             {past.map((p) => (
//               <li key={p.report_id}>
//                 <button onClick={() => p.status === "completed" && openPast(p.report_id)}
//                   className={p.status === "completed" ? "text-blue-300 underline" : "text-slate-500"}>
//                   Hour {p.prediction_hour} · {p.status}
//                 </button>
//                 <span className="text-slate-500"> · {p.created_at ? new Date(p.created_at).toLocaleString() : ""}</span>
//               </li>
//             ))}
//           </ul>
//         </section>
//       )}
//     </div>
//   );
// }

import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Loader2, Sparkles } from "lucide-react";
import ReportViewer from "../components/ReportViewer";
import { generateReport, getReport, getReportForPrediction, listReports } from "../services/reportService";

/** Open as:  /reports?dataset=13924&hour=43   (dataset Patient_ID)
 *       or:  /reports?patient=5&hour=43       (internal patients.id)   */
export default function Reports() {
  const [params] = useSearchParams();
  const dataset = params.get("dataset");
  const patient = params.get("patient");
  const hour = params.get("hour");
  const ready = hour !== null && (dataset || patient);

  const [data, setData] = useState(null);
  const [past, setPast] = useState([]);
  const [state, setState] = useState("idle"); // idle | loading | generating
  const [error, setError] = useState(null);

  const idParams = dataset ? { dataset_patient_id: Number(dataset) } : { patient_id: Number(patient) };

  const refreshPast = () => listReports(idParams).then((r) => setPast(r.data)).catch(() => {});

  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    setData(null); setError(null); setState("loading");
    getReportForPrediction({ ...idParams, prediction_hour: Number(hour) })
      .then((r) => { if (!cancelled) setData(r.data); })
      .catch((e) => {
        if (cancelled || e.response?.status === 404) return;      // 404 = no report yet
        setError(e.response?.data?.detail?.message || e.response?.data?.detail || e.message);
      })
      .finally(() => { if (!cancelled) setState("idle"); });
    refreshPast();
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dataset, patient, hour]);

  const generate = async (regenerate) => {
    setError(null); setState("generating");
    try {
      const r = await generateReport({ ...idParams, prediction_hour: Number(hour), regenerate });
      setData(r.data);
      refreshPast();
    } catch (e) {
      const d = e.response?.data?.detail;
      setError(typeof d === "string" ? d : d?.message ? `${d.message}${d.issues?.length ? " — " + d.issues.join("; ") : ""}` : e.message);
    } finally {
      setState("idle");
    }
  };

  const openPast = async (id) => {
    setError(null);
    try { setData((await getReport(id)).data); } catch (e) { setError(e.message); }
  };

  if (!ready) {
    return (
      <div className="rounded-xl border border-dashed border-slate-700 p-8 text-center">
        <h1 className="text-lg font-semibold text-white">Agentic AI Reports</h1>
        <p className="mt-2 text-sm text-slate-400">
          Open a patient and press <b>AI report</b> to create a report for the hour you are viewing.
        </p>
        <Link to="/patients" className="mt-4 inline-block text-sm text-blue-300 underline">Go to patients</Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-white">Agentic AI report</h1>
        <div className="flex gap-2">
          {data && (
            <button disabled={state !== "idle"} onClick={() => generate(true)}
              className="rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50">
              Regenerate
            </button>
          )}
          {!data && state !== "loading" && (
            <button disabled={state !== "idle"} onClick={() => generate(false)}
              className="flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-500 disabled:opacity-50">
              {state === "generating" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {state === "generating" ? "Generating…" : "Generate AI report"}
            </button>
          )}
        </div>
      </div>

      {state === "generating" && (
        <p className="text-sm text-slate-400">
          Collecting evidence, asking Gemini, and checking the answer. This can take up to a minute.
        </p>
      )}
      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{error}</div>
      )}
      {state === "loading" && <p className="text-sm text-slate-400">Loading…</p>}
      {!data && state === "idle" && !error && (
        <p className="text-sm text-slate-400">
          No report exists yet for hour {hour}. Reports are created on demand.
        </p>
      )}

      {data && <ReportViewer data={data} />}

      {past.length > 0 && (
        <section className="rounded-xl border border-slate-800 bg-slate-900 p-5">
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Earlier reports for this patient</h3>
          <ul className="space-y-1 text-sm">
            {past.map((p) => (
              <li key={p.report_id}>
                <button onClick={() => p.status === "completed" && openPast(p.report_id)}
                  className={p.status === "completed" ? "text-blue-300 underline" : "text-slate-500"}>
                  Hour {p.prediction_hour} · {p.status}
                </button>
                <span className="text-slate-500"> · {p.created_at ? new Date(p.created_at).toLocaleString() : ""}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}