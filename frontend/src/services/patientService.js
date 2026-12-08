// import api from './api'

// export const listPatients = (params = {}) =>
//   api.get('/patients', { params }).then(r => r.data)

// export const listPatientsWithExplanations = () =>
//   api.get('/patients/with-explanations').then(r => r.data)

// export const getStoredExplanation = (patientId, hour) =>
//   api.get(`/patients/${patientId}/predictions/${hour}/explanation`).then(r => r.data)

import api from "./api";

export const getPatientsOverview = (params) => api.get("/patients-overview", { params });
export const getPatient = (id) => api.get(`/patients/${id}`);
export const getObservations = (id) => api.get(`/patients/${id}/observations`);