const BAR = {
  blue: "bg-blue-500", red: "bg-red-500", amber: "bg-amber-500",
  green: "bg-green-500", slate: "bg-slate-500",
};

export default function StatCard({ label, value, hint, accent = "slate", icon: Icon }) {
  return (
    <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
      <div className={`h-1 ${BAR[accent]}`} />
      <div className="p-4">
        <div className="flex items-start justify-between">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</p>
          {Icon && <Icon className="h-5 w-5 text-slate-500" />}
        </div>
        <p className="mt-2 text-3xl font-bold text-white">{value ?? "—"}</p>
        {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
      </div>
    </div>
  );
}