import { riskBand } from "../utils/risk";

export default function RiskBadge({ probability, threshold }) {
  const b = riskBand(probability, threshold);
  return (
    <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold ${b.badge}`}>
      {b.label}
    </span>
  );
}