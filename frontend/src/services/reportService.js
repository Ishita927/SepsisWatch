// import api from "./api";

// // These return the raw axios response (like your other services); read `.data` from it.
// export const generateReport = (body) => api.post("/reports/generate", body, { timeout: 180000 });
// export const getReportForPrediction = (params) => api.get("/reports/by-prediction", { params });
// export const getReport = (id) => api.get(`/reports/${id}`);
// export const listReports = (params) => api.get("/reports", { params });

import api from "./api";

export const getPatientReports = (patientId) => api.get(`/patients/${patientId}/reports`);
export const generateReport = (patientId) => api.post(`/patients/${patientId}/reports`);