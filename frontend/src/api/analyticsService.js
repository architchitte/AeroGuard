import axios from 'axios';
import { API_BASE_URL, ML_REQUEST_TIMEOUT_MS } from './apiConfig';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const analyticsService = {
  /* ---------- Health ---------- */
  checkHealth: async () => {
    try {
      const response = await apiClient.get('/api/v1/health');
      return response.data;
    } catch {
      return { status: 'offline', timestamp: new Date().toISOString() };
    }
  },

  /* ---------- Verified Historical Observations ---------- */
  getHistoricalAnalysis: async (timeRange, city = 'Mumbai') => {
    const response = await apiClient.get(
      `/api/v1/realtime-aqi/history/${encodeURIComponent(city)}`,
      { params: { days: timeRange }, timeout: ML_REQUEST_TIMEOUT_MS }
    );

    if (response.data?.status !== 'success') {
      throw new Error(response.data?.detail || 'Failed to load historical data');
    }

    const rows = (response.data.data || []).map((item) => ({
      date: new Date(`${item.date}T00:00:00`).toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
      }),
      isoDate: item.date,
      pm25: item.pm25 ?? null,
      pm10: item.pm10 ?? null,
      no2: item.no2 ?? null,
      o3: item.o3 ?? null,
      aqi: item.aqi ?? null,
      source: item.source,
    }));

    return {
      rows,
      limitedHistory: Boolean(response.data.limited_history),
      note: response.data.note || null,
    };
  },

  /* ---------- Genuine ML Explainable AI (TreeSHAP + Measured Drivers) ---------- */
  getFeatureImportance: async (city = 'Mumbai', aqi = null) => {
    const params = { city };
    if (aqi != null && Number.isFinite(Number(aqi))) {
      params.aqi = Number(aqi);
    }
    const res = await apiClient.get('/api/v1/analytics/xai', {
      params,
      timeout: ML_REQUEST_TIMEOUT_MS,
    });
    if (res.data?.status !== 'success') {
      throw new Error('Failed to fetch XAI attributions');
    }
    return {
      xai: res.data.xai || [],
      pollutantDrivers: res.data.pollutant_drivers || [],
      method: res.data.method || 'XGBoost TreeSHAP',
      modelPrediction: res.data.model_prediction,
    };
  },

  /* ---------- Live Pollutant Composition ---------- */
  getPollutantComposition: async (city = 'Mumbai') => {
    const res = await apiClient.get(`/api/v1/realtime-aqi/city/${encodeURIComponent(city)}`);
    if (res.data?.status !== 'success' || !res.data?.data) {
      throw new Error('Failed to fetch pollutant composition');
    }
    const d = res.data.data;
    const pol = d.pollutants || {};
    const entries = [
      { name: 'PM2.5', val: pol.pm25 ?? d.iaqi?.pm25?.v ?? null },
      { name: 'PM10', val: pol.pm10 ?? d.iaqi?.pm10?.v ?? null },
      { name: 'NO2', val: pol.no2 ?? d.iaqi?.no2?.v ?? null },
      { name: 'O3', val: pol.o3 ?? d.iaqi?.o3?.v ?? null },
      { name: 'SO2', val: pol.so2 ?? d.iaqi?.so2?.v ?? null },
      { name: 'CO', val: pol.co ?? d.iaqi?.co?.v ?? null },
    ].filter((e) => e.val != null && Number(e.val) > 0);

    const total = entries.reduce((sum, e) => sum + Number(e.val), 0);
    if (total <= 0) return [];

    return entries.map((e) => ({
      name: e.name,
      value: Math.round((Number(e.val) / total) * 100),
      raw: Number(e.val),
    }));
  },

  /* ---------- Groq AI Briefing ---------- */
  getAIBriefing: async (city, persona = 'General Public') => {
    try {
      const res = await apiClient.get('/api/v1/ai/briefing', {
        params: { city, persona },
        timeout: ML_REQUEST_TIMEOUT_MS,
      });
      return res.data;
    } catch (e) {
      if (e.response && e.response.status === 429) {
        throw new Error('RATE_LIMITED');
      }
      throw new Error(e?.response?.data?.detail || 'AI briefing service unavailable');
    }
  },
};
