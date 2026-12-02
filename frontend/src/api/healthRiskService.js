/**
 * Health Risk Service
 *
 * Integrates with the AeroGuard Health Risk Assessment API with honest offline fallback.
 */

import axios from 'axios';
import { API_BASE_URL } from './apiConfig';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 12000,
  headers: {
    'Content-Type': 'application/json',
  },
});

const MEDICAL_DISCLAIMER =
  'Informational preventive guidance based on US-EPA AQI standards — not a medical diagnosis or substitute for professional medical advice.';

export const getHealthRisk = async (
  aqi,
  location = null,
  pollutant = 'PM2.5',
  persona = 'General Public'
) => {
  try {
    const params = { aqi, pollutant, persona };
    if (location) params.location = location;

    const response = await apiClient.get('/api/v1/health-risk/', { params });
    const d = response.data;
    const category = d.risk_category || classifyAQI(aqi);
    const riskLevel = d.risk_level || getRiskLevel(category);

    return {
      timestamp: new Date().toISOString(),
      location,
      aqi: {
        value: d.aqi ?? aqi,
        primary_pollutant: d.primary_pollutant || pollutant,
        category,
        color_code: d.color_code || getColorCode(category),
        risk_level: riskLevel,
      },
      health_assessment: {
        description: d.description || getDescription(category),
        health_implications: d.health_implications || getHealthImplications(category),
        cautionary_statement: d.cautionary_statement || getCautionaryStatement(category),
        at_risk_groups: d.at_risk_groups || getAtRiskGroups(category),
      },
      recommendations: {
        general_advice: d.actionable_advice?.[0] || getGeneralAdvice(category),
        precautions: d.precautions || getPrecautions(category),
        activity_recommendations:
          d.activity_recommendations || getActivityRecommendations(category),
      },
      persona_advice: {
        advice: d.actionable_advice || [],
      },
      disclaimer: d.disclaimer || MEDICAL_DISCLAIMER,
      model_source: d.model_source || 'AeroGuard EPA Rules API',
    };
  } catch (error) {
    console.warn('Health risk API unreachable, using offline EPA rules:', error.message);
    return getOfflineFallbackHealthRisk(aqi, location, pollutant, persona);
  }
};

export const getMultiPersonaAdvice = async (
  aqi,
  location,
  personas = ['General Public', 'Children / Elderly', 'Outdoor Workers / Athletes']
) => {
  const results = await Promise.all(
    personas.map((persona) => getHealthRisk(aqi, location, 'PM2.5', persona))
  );

  return personas.reduce((acc, persona, index) => {
    acc[persona] = results[index];
    return acc;
  }, {});
};

const getOfflineFallbackHealthRisk = (aqi, location, pollutant, persona) => {
  const category = classifyAQI(aqi);
  const riskLevel = getRiskLevel(category);
  const advice = getGeneralAdvice(category);

  return {
    timestamp: new Date().toISOString(),
    location,
    persona,
    aqi: {
      value: aqi,
      primary_pollutant: pollutant,
      category,
      color_code: getColorCode(category),
      risk_level: riskLevel,
    },
    health_assessment: {
      description: getDescription(category),
      health_implications: getHealthImplications(category),
      cautionary_statement: getCautionaryStatement(category),
      at_risk_groups: getAtRiskGroups(category),
    },
    recommendations: {
      general_advice: advice,
      precautions: getPrecautions(category),
      activity_recommendations: getActivityRecommendations(category),
    },
    persona_advice: { advice: [advice] },
    disclaimer: MEDICAL_DISCLAIMER,
    model_source: 'Offline EPA Rules Fallback',
  };
};

const classifyAQI = (aqi) => {
  if (aqi <= 50) return 'Good';
  if (aqi <= 100) return 'Moderate';
  if (aqi <= 150) return 'Unhealthy for Sensitive Groups';
  if (aqi <= 200) return 'Unhealthy';
  if (aqi <= 300) return 'Very Unhealthy';
  return 'Hazardous';
};

const getRiskLevel = (category) => {
  const mapping = {
    Good: 'Low',
    Moderate: 'Moderate',
    'Unhealthy for Sensitive Groups': 'Moderate',
    Unhealthy: 'High',
    'Very Unhealthy': 'High',
    Hazardous: 'Hazardous',
  };
  return mapping[category] || 'Moderate';
};

const getColorCode = (category) => {
  const colors = {
    Good: '#00E400',
    Moderate: '#FFFF00',
    'Unhealthy for Sensitive Groups': '#FF7E00',
    Unhealthy: '#FF0000',
    'Very Unhealthy': '#8F3F97',
    Hazardous: '#7E0023',
  };
  return colors[category] || '#9BA3AF';
};

const getDescription = (category) => {
  const descriptions = {
    Good: 'Air quality is satisfactory, and air pollution poses little or no risk.',
    Moderate: 'Air quality is acceptable; unusually sensitive individuals may experience mild symptoms.',
    'Unhealthy for Sensitive Groups': 'Members of sensitive groups may experience respiratory symptoms.',
    Unhealthy: 'Everyone may begin to experience health effects; sensitive groups face greater risk.',
    'Very Unhealthy': 'Health alert: the risk of respiratory and cardiovascular strain is increased for everyone.',
    Hazardous: 'Health warning of emergency conditions affecting the entire population.',
  };
  return descriptions[category] || '';
};

const getHealthImplications = (category) => {
  const implications = {
    Good: ['No health concerns', 'Air quality satisfactory'],
    Moderate: ['Acceptable for most people', 'Sensitive individuals should be cautious'],
    'Unhealthy for Sensitive Groups': ['Sensitive groups may experience effects', 'Mild respiratory irritation possible'],
    Unhealthy: ['Increased likelihood of airway irritation', 'Cardiovascular and respiratory strain'],
    'Very Unhealthy': ['Serious health effects for all', 'Significant respiratory discomfort possible'],
    Hazardous: ['Emergency health conditions', 'Severe health effects expected'],
  };
  return implications[category] || [];
};

const getCautionaryStatement = (category) => {
  const statements = {
    Good: 'Enjoy outdoor activities.',
    Moderate: 'Unusually sensitive people should consider limiting prolonged outdoor exertion.',
    'Unhealthy for Sensitive Groups': 'Sensitive groups should reduce prolonged or heavy outdoor exertion.',
    Unhealthy: 'Everyone should reduce prolonged or heavy outdoor exertion.',
    'Very Unhealthy': 'Everyone should avoid prolonged or heavy outdoor exertion.',
    Hazardous: 'Everyone should avoid all outdoor exertion.',
  };
  return statements[category] || '';
};

const getAtRiskGroups = (category) => {
  const groups = {
    Good: [],
    Moderate: ['Unusually sensitive people'],
    'Unhealthy for Sensitive Groups': ['Children', 'Elderly', 'People with asthma', 'People with heart disease'],
    Unhealthy: ['Everyone', 'Especially sensitive groups'],
    'Very Unhealthy': ['Everyone', 'Serious effects on sensitive groups'],
    Hazardous: ['Everyone', 'Emergency conditions'],
  };
  return groups[category] || [];
};

const getGeneralAdvice = (category) => {
  const advice = {
    Good: "It's a great day to be active outside.",
    Moderate: 'Enjoy outdoor activities, while sensitive individuals watch for symptoms.',
    'Unhealthy for Sensitive Groups': 'Sensitive groups should limit prolonged outdoor activities.',
    Unhealthy: 'Everyone should limit prolonged outdoor activities.',
    'Very Unhealthy': 'Avoid outdoor activities and stay indoors with filtered air.',
    Hazardous: 'Remain indoors with windows sealed and keep exertion minimal.',
  };
  return advice[category] || '';
};

const getPrecautions = (category) => {
  const precautions = {
    Good: [],
    Moderate: ['Monitor air quality', 'Watch for symptoms'],
    'Unhealthy for Sensitive Groups': ['Limit outdoor time', 'Wear N95 mask if going outside', 'Keep medications accessible'],
    Unhealthy: ['Stay indoors when possible', 'Wear N95 mask outdoors', 'Use HEPA air purifier'],
    'Very Unhealthy': ['Avoid all outdoor activity', 'Keep windows closed', 'Run air purifier continuously'],
    Hazardous: ['Seal windows and doors', 'Use HEPA air purifier', 'Follow emergency protocols'],
  };
  return precautions[category] || [];
};

const getActivityRecommendations = (category) => {
  const recommendations = {
    Good: { outdoor: 'All activities appropriate', indoor: 'No restrictions', exercise: 'Normal exercise routine' },
    Moderate: { outdoor: 'Acceptable for most people', indoor: 'No restrictions', exercise: 'Pace heavy exertion if sensitive' },
    'Unhealthy for Sensitive Groups': { outdoor: 'Limit prolonged exertion', indoor: 'Move strenuous activities indoors', exercise: 'Reduce intensity for sensitive groups' },
    Unhealthy: { outdoor: 'Reduce outdoor exertion', indoor: 'Move activities indoors', exercise: 'Reduce intensity for everyone' },
    'Very Unhealthy': { outdoor: 'Avoid outdoor activities', indoor: 'Stay indoors with air purification', exercise: 'Light indoor activity only' },
    Hazardous: { outdoor: 'Avoid all outdoor exposure', indoor: 'Remain indoors in sealed environment', exercise: 'Minimal activity' },
  };
  return recommendations[category] || {};
};

export const healthRiskService = {
  getHealthRisk,
  getMultiPersonaAdvice,
  classifyAQI,
  getColorCode,
  getRiskLevel,
};

export default healthRiskService;
