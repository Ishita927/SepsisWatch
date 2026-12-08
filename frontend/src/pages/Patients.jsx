import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Search } from "lucide-react";
import { useApi } from "../hooks/useApi";
import { getPatientsOverview } from "../services/patientService";
import Panel from "../components/Panel";
import RiskBar from "../components/RiskBar";
import RiskBadge from "../components/RiskBadge";
import { Loading, ErrorBox, Empty } from "../components/Feedback";
import { genderLabel } from "../utils/risk";

const PAGE_SIZE = 25;
const select = "rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 outline-none";

export default function Patients() {
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [label, setLabel] = useState("");
  const [minRisk, setMinRisk] = useState("");
  const [sort, setSort] = useState("risk_desc");
  const [page, setPage] = useState(0);

  useEffect(() => {
    const t = setTimeout(() => { setDebounced(search.trim()); setPage(0); }, 300);
    return () => clearTimeout(t);
  }, [search]);

  const { data, loading, error } = useApi(() => {
    const params = { sort, skip: page * PAGE_SIZE, limit: PAGE_SIZE };
    if (debounced) params.search = debounced;
    if (label !== "") params.label = label;
    if (minRisk !== "") params.min_risk = minRisk;
    return getPatientsOverview(params);
  }, [debounced, label, minRisk, sort, page]);

  const total = data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-white">Patients</h1>
        <Link to="/patients/new" className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-500">
          + Add patient
        </Link>
      </div>

      <Panel>
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative min-w-[220px] flex-1">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search by patient ID..."
              className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 text-sm outline-none focus:border-blue-500" />
          </div>
          <select className={select} value={label} onChange={(e) => { setLabel(e.target.value); setPage(0); }}>
            <option value="">All predictions</option>
            <option value="1">Predicted positive</option>
            <option value="0">Predicted negative</option>
          </select>
          <select className={select} value={minRisk} onChange={(e) => { setMinRisk(e.target.value); setPage(0); }}>
            <option value="">Any risk</option>
            <option value="0.1">Risk ≥ 0.10</option>
            <option value="0.33">Risk ≥ 0.33</option>
            <option value="0.6">Risk ≥ 0.60</option>
          </select>
          <select className={select} value={sort} onChange={(e) => { setSort(e.target.value); setPage(0); }}>
            <option value="risk_desc">Highest risk first</option>
            <option value="risk_asc">Lowest risk first</option>
            <option value="hour_desc">Latest prediction hour</option>
            <option value="code">Patient ID</option>
          </select>
        </div>
      </Panel>

      {error && <ErrorBox message={error} />}
      {loading && !data ? <Loading /> : (
        <Panel>
          {data?.items.length === 0 ? <Empty title="No patients match these filters" /> : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
                    <th className="pb-3">Patient ID</th><th className="pb-3">Age</th><th className="pb-3">Gender</th>
                    <th className="pb-3">ICU unit</th><th className="pb-3">Latest risk</th>
                    <th className="pb-3">Status</th><th className="pb-3">Pred. hour</th><th className="pb-3" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {data?.items.map((p) => (
                    <tr key={p.id} onClick={() => navigate(`/patients/${p.id}`)}
                      className="cursor-pointer hover:bg-slate-800/50">
                      <td className="py-3 font-mono text-slate-200">{p.patient_code}</td>
                      <td className="py-3 text-slate-400">{p.age ?? "—"}</td>
                      <td className="py-3 text-slate-400">{genderLabel(p.gender)}</td>
                      <td className="py-3 text-slate-400">{p.icu_unit ?? "—"}</td>
                      <td className="py-3"><RiskBar probability={p.latest?.risk_probability} threshold={p.latest?.threshold} /></td>
                      <td className="py-3"><RiskBadge probability={p.latest?.risk_probability} threshold={p.latest?.threshold} /></td>
                      <td className="py-3 text-slate-400">{p.latest?.hour ?? "—"}</td>
                      <td className="py-3 text-right text-xs text-blue-400">View →</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="mt-4 flex items-center justify-between text-sm text-slate-400">
            <span>{total.toLocaleString()} patients · Page {page + 1} of {pages}</span>
            <div className="flex gap-2">
              <button disabled={page === 0} onClick={() => setPage((x) => x - 1)}
                className="rounded-md border border-slate-700 px-3 py-1 disabled:opacity-40">Prev</button>
              <button disabled={page + 1 >= pages} onClick={() => setPage((x) => x + 1)}
                className="rounded-md border border-slate-700 px-3 py-1 disabled:opacity-40">Next</button>
            </div>
          </div>
        </Panel>
      )}
    </div>
  );
}