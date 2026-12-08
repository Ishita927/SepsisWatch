import api from './api'

const post = url => api.post(url).then(r => r.data)

export const startReplay = (patientId, speed = 1) =>
  api.post(`/replay/start/${patientId}`, { speed }).then(r => r.data)
export const pauseReplay = id => post(`/replay/${id}/pause`)
export const resumeReplay = id => post(`/replay/${id}/resume`)
export const nextReplay = id => post(`/replay/${id}/next`)
export const previousReplay = id => post(`/replay/${id}/previous`)
export const getReplayState = id => api.get(`/replay/${id}/state`).then(r => r.data)
export const getReplayHistory = id => api.get(`/replay/${id}/history`).then(r => r.data)
