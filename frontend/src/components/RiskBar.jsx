import { riskBand, pct } from "../utils/risk";

export default function RiskBar({ probability, threshold }) {
  const b = riskBand(probability, threshold);
  const width = Math.min(100, Math.max(0, (probability ?? 0) * 100));
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-24 rounded-full bg-slate-800">
        <div className={`h-1.5 rounded-full ${b.bar}`} style={{ width: `${width}%` }} />
      </div>
      <span className={`text-xs font-semibold ${b.text}`}>{pct(probability)}</span>
    </div>
  );
}