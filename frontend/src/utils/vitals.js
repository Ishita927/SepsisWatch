export const VITALS = ["HR", "O2Sat", "Temp", "SBP", "MAP", "DBP", "Resp"];
export const TEMPLATE_CSV = "Hour,HR,O2Sat,Temp,SBP,MAP,DBP,Resp\n0,82,97,36.9,121,80,62,16\n1,84,97,,119,78,60,17\n";

const ALIASES = { hour: "hour", hr: "HR", heartrate: "HR", o2sat: "O2Sat", spo2: "O2Sat", temp: "Temp",
  temperature: "Temp", sbp: "SBP", map: "MAP", dbp: "DBP", resp: "Resp", rr: "Resp", respiration: "Resp" };

/** Parse pasted/uploaded CSV (comma, semicolon or tab). Blank cells = not measured. */
export function parseVitalsCsv(text) {
  const lines = String(text).split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  if (lines.length < 2) return { rows: [], errors: ["Add a header line (Hour,HR,O2Sat,Temp,SBP,MAP,DBP,Resp) and at least one data line."] };
  const delim = [",", ";", "\t"].sort((a, b) => lines[0].split(b).length - lines[0].split(a).length)[0];
  const head = lines[0].split(delim).map((h) => ALIASES[h.trim().toLowerCase().replace(/[^a-z0-9]/g, "")]);
  if (!head.includes("hour")) return { rows: [], errors: ["The header must contain an 'Hour' column."] };
  const rows = [], errors = [];
  lines.slice(1).forEach((line, i) => {
    const cells = line.split(delim);
    const row = { hour: null };
    VITALS.forEach((v) => { row[v] = null; });
    head.forEach((name, j) => {
      if (!name) return;
      const raw = (cells[j] ?? "").trim();
      if (raw === "" || raw.toLowerCase() === "nan" || raw.toLowerCase() === "na") return;
      const n = Number(raw);
      if (Number.isNaN(n)) errors.push(`Line ${i + 2}: '${raw}' is not a number (${name}).`);
      else row[name] = n;
    });
    if (row.hour === null || !Number.isInteger(row.hour)) errors.push(`Line ${i + 2}: Hour must be a whole number.`);
    else rows.push(row);
  });
  return { rows, errors };
}

/** 30 hours of SYNTHETIC vitals that drift toward a deteriorating pattern. Not a real patient. */
export function demoRows(n = 30) {
  let seed = 7;
  const noise = (amp) => { seed = (seed * 1664525 + 1013904223) % 4294967296; return (seed / 4294967296 - 0.5) * 2 * amp; };
  return Array.from({ length: n }, (_, h) => {
    const t = h / (n - 1);
    return {
      hour: h,
      HR: Math.round(80 + 36 * t + noise(3)),
      O2Sat: Math.round(97 - 4 * t + noise(0.6)),
      Temp: h % 3 === 2 ? null : Math.round((36.8 + 1.3 * t + noise(0.1)) * 10) / 10,
      SBP: Math.round(122 - 22 * t + noise(3)),
      MAP: Math.round(82 - 18 * t + noise(2)),
      DBP: Math.round(64 - 14 * t + noise(2)),
      Resp: Math.round(16 + 10 * t + noise(1)),
    };
  });
}