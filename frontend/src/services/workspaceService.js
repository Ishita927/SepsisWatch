import api from "./api";

// Raw axios responses (same style as your other services): read `.data` from them.
export const listPatients = (params) => api.get("/workspace/patients", { params });
export const getPatient = (id) => api.get(`/workspace/patients/${id}`);
export const createPatient = (body) => api.post("/workspace/patients", body);
export const listObservations = (id) => api.get(`/workspace/patients/${id}/observations`);
export const addObservations = (id, rows) => api.post(`/workspace/patients/${id}/observations`, { rows });
export const runPredictions = (id) => api.post(`/workspace/patients/${id}/predict`, null, { timeout: 120000 });
export const getPredictions = (id) => api.get(`/workspace/patients/${id}/predictions`);

export const replayStart = (patient_id, speed = 1) => api.post("/workspace/replay/start", { patient_id, speed });
export const replayState = (sid) => api.get(`/workspace/replay/${sid}`);
export const replayAction = (sid, action) => api.post(`/workspace/replay/${sid}/${action}`);

export const getOverview = () => api.get("/account/overview");
export const updateProfile = (full_name) => api.patch("/account/profile", { full_name });
export const changePassword = (current_password, new_password) =>
  api.post("/account/change-password", { current_password, new_password });

/** One readable message from any error the API can return. */
export function errorText(e) {
  if (!e.response) return "Could not reach the server. Is the backend running?";
  const d = e.response.data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => `${(x.loc || []).slice(1).join(".")}: ${x.msg}`).join("; ");
  if (d && typeof d === "object") {
    const rows = (d.errors || []).slice(0, 6)
      .map((x) => (x.row ? `row ${x.row}: ${x.error}` : x.hour !== undefined ? `hour ${x.hour}${x.error ? ": " + x.error : ""}` : ""))
      .filter(Boolean);
    return [d.message, ...rows].filter(Boolean).join(" — ");
  }
  return e.message;
}