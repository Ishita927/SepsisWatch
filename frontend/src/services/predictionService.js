// import api from './api'

// export const listSavedExplanations = () =>
//   api.get('/explanations/saved').then(r => r.data)

// export const getSavedExplanation = (patientId, hour) =>
//   api.get(`/explanations/saved/${patientId}/${hour}`).then(r => r.data)

// export const computeExplanation = payload =>
//   api.post('/explanations/compute', payload).then(r => r.data)

import api from "./api";

export const getPredictions = (patientId) => api.get(`/patients/${patientId}/predictions`);