import axios from 'axios';
import { API_BASE_URL } from './apiConfig';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

const getRiskLevel = (aqi) => {
  if (aqi <= 50) return { level: 'Good', recommendation: 'Air quality is satisfactory.' };
  if (aqi <= 100) return { level: 'Moderate', recommendation: 'Sensitive individuals should limit prolonged outdoor exertion.' };
  if (aqi <= 150) return { level: 'Unhealthy for Sensitive Groups', recommendation: 'Vulnerable groups should reduce outdoor activity.' };
  if (aqi <= 200) return { level: 'Unhealthy', recommendation: 'Everyone should avoid prolonged outdoor exertion.' };
  if (aqi <= 300) return { level: 'Very Unhealthy', recommendation: 'Avoid all outdoor activities.' };
  return { level: 'Hazardous', recommendation: 'Health warning of emergency conditions.' };
};

export const dashboardService = {
  getOverview: async (city, _persona, lat = null, lon = null) => {
    const endpoint =
      lat != null && lon != null
        ? `/api/v1/realtime-aqi/coordinates?latitude=${encodeURIComponent(lat)}&longitude=${encodeURIComponent(lon)}`
        : `/api/v1/realtime-aqi/city/${encodeURIComponent(city)}`;

    let aqiData = null;
    try {
      const aqiResponse = await apiClient.get(endpoint);
      if (aqiResponse.data?.status === 'success' && aqiResponse.data?.data) {
        aqiData = aqiResponse.data.data;
      } else {
        throw new Error('Unexpected AQI API response structure.');
      }
    } catch (err) {
      const detail = err?.response?.data?.detail || err.message || `Could not fetch live AQI for ${city}`;
      throw new Error(detail);
    }

    const currentVal = Number(aqiData.aqi);
    const risk = getRiskLevel(currentVal);
    const rawPollutants = aqiData.pollutants || {};
    const pollutants = {};

    for (const [key, val] of Object.entries(rawPollutants)) {
      if (val != null && Number.isFinite(Number(val))) {
        pollutants[key] = { value: Number(val), trend: 'flat' };
      }
    }

    // Fallback to iaqi node if pollutants map wasn't populated
    if (Object.keys(pollutants).length === 0 && aqiData.iaqi) {
      for (const [key, node] of Object.entries(aqiData.iaqi)) {
        if (['pm25', 'pm10', 'no2', 'o3', 'so2', 'co'].includes(key) && node?.v != null) {
          pollutants[key] = { value: Number(node.v), trend: 'flat' };
        }
      }
    }

    const stationCity =
      (typeof aqiData.city === 'object' ? aqiData.city?.name : aqiData.city) ||
      aqiData.station ||
      city;

    return {
      location: {
        city: stationCity,
        lat: aqiData.lat ?? lat,
        lon: aqiData.lon ?? lon,
      },
      current_aqi: {
        value: currentVal,
        category: aqiData.category || risk.level,
        dominant_pollutant: aqiData.dominant_pollutant || aqiData.dominentpol || 'pm25',
        updated_at: aqiData.timestamp || new Date().toISOString(),
      },
      pollutants,
      weather: {
        temp: aqiData.temperature ?? null,
        humidity: aqiData.humidity ?? null,
        wind_speed: aqiData.wind_speed ?? null,
        pressure: aqiData.pressure ?? null,
      },
      risk_assessment: {
        level: risk.level,
        recommendation: risk.recommendation,
        standard_aligned: 'US-EPA',
        ai_explanation: `Live station telemetry for ${stationCity}.`,
        contributing_factors: Object.keys(pollutants).map((p) => p.toUpperCase()),
        context: 'Real-time',
      },
      models_warming_up: false,
    };
  },
};
