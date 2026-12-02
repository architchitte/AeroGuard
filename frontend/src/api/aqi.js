import { API_BASE_URL } from './apiConfig';

const fetchAQI = async (lat, lon) => {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/realtime-aqi/coordinates?latitude=${encodeURIComponent(lat)}&longitude=${encodeURIComponent(lon)}`
  );

  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: ${res.statusText}`);
  }

  const json = await res.json();

  if (json.status !== "success" || !json.data) {
    throw new Error(json.detail || json.message || "Failed to fetch AQI");
  }

  return json.data;
};

const fetchMapData = async () => {
  const res = await fetch(`${API_BASE_URL}/api/v1/realtime-aqi/nationwide`);

  if (!res.ok) {
    throw new Error(`Failed to fetch nationwide AQI: ${res.status}`);
  }

  const json = await res.json();

  if (json.status !== "success" || !Array.isArray(json.data)) {
    throw new Error(json.detail || json.message || "Invalid nationwide AQI data");
  }

  return json.data.map((v) => ({
    uid: v.uid,
    station: v.station || "Monitoring Station",
    lat: v.lat,
    lon: v.lon,
    aqi: v.aqi,
    category: v.category,
  }));
};

export { fetchAQI, fetchMapData };
