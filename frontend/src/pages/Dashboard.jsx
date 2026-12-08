import { useState } from "react";
import { Link } from "react-router-dom";
import { Users, AlertTriangle, Bell, Activity, FileText, RefreshCw } from "lucide-react";
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid,
  Cell, LineChart, Line, ReferenceLine,
} from "recharts";
import { useApi } from "../hooks/useApi";
import {
  getSummary, getTrend, getRecentPredictions, getAlerts, acknowledgeAlert,
} from "../services/dashboardService";
import StatCard from "../components/StatCard";
import Panel from "../components/Panel";
import RiskBar from "../components/RiskBar";
import RiskBadge from "../components/RiskBadge";
import { Loading, ErrorBox, Empty } from "../components/Feedback";
import { DEFAULT_THRESHOLD } from "../utils/risk";

const tip = { background: "#0f172a", border: "1px solid #1e293b", borderRadius: 8 };
const POLL = 15000;

export default function Dashboard() {
  const [reload, setReload] = useState(0);
  const summary = useApi(() => getSummary(), [reload], { pollMs: POLL });
  const trend = useApi(() => getTrend(), [reload], { pollMs: POLL });
  const recent = useApi(() => getRecentPredictions(), [reload], { pollMs: POLL });
  const alerts = useApi(() => getAlerts({ status: "open", limit: 8 }), [reload], { pollMs: POLL });

  const ack = async (id) => {
    await acknowledgeAlert(id);
    setReload((r) => r + 1);
  };

  if (summary.loading && !summary.data) return <Loading />;
  if (summary.error) return <ErrorBox message={summary.error} />;
  const s = summary.data;

  const dist = [
    { name: "< 0.10", value: s.risk_distribution["below_0.10"], color: "#22c55e" },
    { name: "0.10 – 0.33", value: s.risk_distribution["0.10_to_0.33"], color: "#f59e0b" },
    { name: "0.33 – 0.60", value: s.risk_distribution["0.33_to_0.60"], color: "#f97316" },
    { name: "≥ 0.60", value: s.risk_distribution["0.60_and_above"], color: "#ef4444" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <span className="text-xs text-slate-500">
            Auto-refresh every 15 s{summary.updatedAt ? ` · updated ${summary.updatedAt.toLocaleTimeString()}` : ""}
        </span>
        <button onClick={() => setReload((r) => r + 1)}
            className="flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-300 hover:bg-slate-800">
            <RefreshCw className="h-4 w-4" /> Refresh
        </button>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <StatCard label="Total patients" value={s.total_patients.toLocaleString()} icon={Users} accent="blue" hint="In the database" />
        <StatCard label="Above threshold" value={s.patients_above_threshold.toLocaleString()} icon={AlertTriangle} accent="red" hint="Latest prediction" />
        <StatCard label="Open alerts" value={s.open_alerts.toLocaleString()} icon={Bell} accent="amber" hint="Not yet acknowledged" />
        <StatCard label="Predictions" value={s.total_predictions.toLocaleString()} icon={Activity} accent="slate" hint="Stored hourly predictions" />
        <StatCard label="AI reports" value={s.reports_generated.toLocaleString()} icon={FileText} accent="green" hint="Completed reports" />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Risk distribution (latest prediction per patient)">
          <div className="h-64">
            <ResponsiveContainer>
              <BarChart data={dist}>
                <CartesianGrid stroke="#1e293b" vertical={false} />
                <XAxis dataKey="name" stroke="#64748b" fontSize={12} />
                <YAxis stroke="#64748b" fontSize={12} allowDecimals={false} />
                <Tooltip contentStyle={tip} cursor={{ fill: "#1e293b55" }} />
                <Bar dataKey="value" name="Patients" radius={[4, 4, 0, 0]}>
                  {dist.map((d) => <Cell key={d.name} fill={d.color} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Average model risk by prediction hour">
          {trend.data?.length ? (
            <div className="h-64">
              <ResponsiveContainer>
                <LineChart data={trend.data}>
                  <CartesianGrid stroke="#1e293b" vertical={false} />
                  <XAxis dataKey="hour" stroke="#64748b" fontSize={12} />
                  <YAxis stroke="#64748b" fontSize={12} domain={[0, "auto"]} />
                  <Tooltip contentStyle={tip} />
                  <ReferenceLine y={DEFAULT_THRESHOLD} stroke="#ef4444" strokeDasharray="4 4"
                    label={{ value: "threshold", fill: "#ef4444", fontSize: 11 }} />
                  <Line type="monotone" dataKey="avg_risk" name="Avg risk" stroke="#3b82f6" dot={false} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : <Empty title="No trend data yet" />}
        </Panel>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title="Highest-risk patients" className="lg:col-span-1">
          {s.top_risk_patients.length === 0 ? <Empty title="No predictions yet" /> : (
            <ul className="divide-y divide-slate-800">
              {s.top_risk_patients.map((p, i) => (
                <li key={p.patient_id} className="flex items-center justify-between py-2">
                  <Link to={`/patients/${p.patient_id}`} className="text-sm text-slate-200 hover:text-blue-300">
                    <span className="mr-2 text-slate-500">{i + 1}.</span>Patient {p.patient_code}
                  </Link>
                  <RiskBar probability={p.risk_probability} />
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel title="Alert feed" className="lg:col-span-1">
          {!alerts.data?.length ? <Empty title="No open alerts" /> : (
            <ul className="space-y-3">
              {alerts.data.map((a) => (
                <li key={a.id} className="rounded-lg border border-slate-800 bg-slate-950 p-3">
                  <div className="flex items-center justify-between">
                    <Link to={`/patients/${a.patient_id}`} className="text-sm font-semibold text-slate-200 hover:text-blue-300">
                      Patient {a.patient_code}
                    </Link>
                    <span className="text-xs text-slate-500">
                      {a.created_at ? new Date(a.created_at).toLocaleString() : ""}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-400">{a.message}</p>
                  <button onClick={() => ack(a.id)}
                    className="mt-2 rounded-md border border-slate-700 px-3 py-1 text-xs text-slate-300 hover:bg-slate-800">
                    Acknowledge
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel title="Latest predictions" className="lg:col-span-1">
          {!recent.data?.length ? <Empty title="No predictions yet" /> : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-slate-500">
                  <th className="pb-2">Patient</th><th className="pb-2">Hour</th><th className="pb-2">Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {recent.data.map((r) => (
                  <tr key={r.prediction_id}>
                    <td className="py-2">
                      <Link to={`/patients/${r.patient_id}`} className="text-slate-200 hover:text-blue-300">{r.patient_code}</Link>
                    </td>
                    <td className="py-2 text-slate-400">{r.hour}</td>
                    <td className="py-2"><RiskBadge probability={r.risk_probability} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>
      </div>
    </div>
  );
}