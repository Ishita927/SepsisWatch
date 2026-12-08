import api from "./api";

export const getSummary = () => api.get("/dashboard/summary");
export const getTrend = () => api.get("/dashboard/trend");
export const getRecentPredictions = () => api.get("/dashboard/recent-predictions");
export const getAlerts = (params) => api.get("/alerts", { params });
export const acknowledgeAlert = (id) => api.patch(`/alerts/${id}/acknowledge`);
export const getAlertCount = () => api.get("/alerts/count");