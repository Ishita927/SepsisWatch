export const DEFAULT_THRESHOLD = 0.33;

const BANDS = {
  none: { label: "No prediction", badge: "border-slate-600 bg-slate-800 text-slate-300", bar: "bg-slate-600", text: "text-slate-400" },
  low: { label: "Low", badge: "border-green-500/40 bg-green-500/10 text-green-400", bar: "bg-green-500", text: "text-green-400" },
  moderate: { label: "Moderate", badge: "border-amber-500/40 bg-amber-500/10 text-amber-400", bar: "bg-amber-500", text: "text-amber-400" },
  above: { label: "Above threshold", badge: "border-orange-500/40 bg-orange-500/10 text-orange-400", bar: "bg-orange-500", text: "text-orange-400" },
  high: { label: "High", badge: "border-red-500/40 bg-red-500/10 text-red-400", bar: "bg-red-500", text: "text-red-400" },
};

export function riskBand(p, threshold = DEFAULT_THRESHOLD) {
  if (p === null || p === undefined) return BANDS.none;
  if (p >= 0.6) return BANDS.high;
  if (p >= threshold) return BANDS.above;
  if (p >= 0.1) return BANDS.moderate;
  return BANDS.low;
}

export const pct = (p) => (p === null || p === undefined ? "—" : `${(p * 100).toFixed(1)}%`);

// Gender is stored as a code. Change this map ONLY after you confirm the encoding in your notebook.
export const genderLabel = (g) => (g === null || g === undefined ? "—" : `Code ${g}`);