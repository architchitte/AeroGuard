/**
 * Historical Analysis Service
 *
 * Integrates with the AeroGuard Historical Analysis & ML Ensemble API.
 */

import axios from 'axios';
import { API_BASE_URL, ML_REQUEST_TIMEOUT_MS } from './apiConfig';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const getForecast = async (location, hours = 6) => {
  const response = await apiClient.get('/api/v1/historical-analysis/forecast', {
    params: { location, hours },
    timeout: ML_REQUEST_TIMEOUT_MS,
  });
  return response.data;
};

export const getHistoricalTrends = async (location, days = 14) => {
  const response = await apiClient.get('/api/v1/historical-analysis/trends', {
    params: { location, days },
    timeout: ML_REQUEST_TIMEOUT_MS,
  });
  return response.data;
};

export const getPatternAnalysis = async (location) => {
  const response = await apiClient.get('/api/v1/historical-analysis/patterns', {
    params: { location },
    timeout: ML_REQUEST_TIMEOUT_MS,
  });
  return response.data;
};

export const historicalAnalysisService = {
  getForecast,
  getHistoricalTrends,
  getPatternAnalysis,
};

export default historicalAnalysisService;
