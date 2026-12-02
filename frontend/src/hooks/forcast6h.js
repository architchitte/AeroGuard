import { useEffect, useState } from "react";
import axios from "axios";
import { API_BASE_URL, ML_REQUEST_TIMEOUT_MS } from "../api/apiConfig";

export const useForecast6h = (location) => {
  const [forecast6h, setForecast6h] = useState([]);
  const [currentAqi, setCurrentAqi] = useState(null);
  const [summary, setSummary] = useState(null);
  const [components, setComponents] = useState(null);
  const [modelMetadata, setModelMetadata] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!location?.name) return;

    let cancelled = false;

    const fetchForecast = async () => {
      setLoading(true);
      setError(null);
      try {
        const params = new URLSearchParams();
        if (location.lat != null) params.append("latitude", location.lat);
        if (location.lon != null) params.append("longitude", location.lon);

        const qs = params.toString();
        const url = `${API_BASE_URL}/api/v1/forecast/${encodeURIComponent(location.name)}/6h${qs ? `?${qs}` : ""}`;
        const res = await axios.get(url, { timeout: ML_REQUEST_TIMEOUT_MS });

        if (!cancelled) {
          setForecast6h(res.data?.forecast || []);
          setCurrentAqi(res.data?.current_aqi ?? null);
          setSummary(res.data?.summary || null);
          setComponents(res.data?.components || null);
          setModelMetadata(res.data?.model_metadata || null);
        }
      } catch (err) {
        if (!cancelled) {
          console.error("6H Forecast fetch failed:", err);
          setForecast6h([]);
          setSummary(null);
          setComponents(null);
          setError(
            err?.response?.data?.detail ||
              (err?.code === "ECONNABORTED"
                ? "The ML service is taking longer than expected to wake up. Please try again."
                : "6-hour forecast temporarily unavailable.")
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    fetchForecast();
    return () => {
      cancelled = true;
    };
  }, [location?.name, location?.lat, location?.lon]);

  return { forecast6h, currentAqi, summary, components, modelMetadata, loading, error };
};
