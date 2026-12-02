import React, { useState, useEffect, useMemo } from "react";
import {
  MapContainer,
  TileLayer,
  Circle,
  CircleMarker,
  Tooltip,
  useMap,
  Polyline,
} from "react-leaflet";
import { useNavigate } from "react-router-dom";
import "leaflet/dist/leaflet.css";
import {
  Maximize,
  ZoomIn,
  Globe,
  Wind,
  Droplets,
  CloudRain,
  Activity,
  ChevronRight,
  X,
  MapPin,
} from "lucide-react";

import { API_BASE_URL } from "../api/apiConfig";
import LocationSearch from "../Components/LocationSelector";
import { fetchAQI, fetchMapData } from "../api/aqi";
import HeatmapLayer from "./HeatmapLayer";

const INDIA_CENTER = [20.59, 78.96];
const INDIA_BOUNDS = [
  [5.0, 65.0],
  [38.5, 100.0],
];

// 10x10 Regional Grid across India's geographic bounds (6.5..37.5 N, 68.1..97.4 E)
function GridLines() {
  const lines = useMemo(() => {
    const out = [];
    const latMin = 6.5;
    const latMax = 37.5;
    const lonMin = 68.1;
    const lonMax = 97.4;
    const latStep = (latMax - latMin) / 10;
    const lonStep = (lonMax - lonMin) / 10;

    for (let i = 0; i <= 10; i++) {
      const lat = latMin + i * latStep;
      out.push([[lat, lonMin], [lat, lonMax]]);
    }
    for (let j = 0; j <= 10; j++) {
      const lon = lonMin + j * lonStep;
      out.push([[latMin, lon], [latMax, lon]]);
    }
    return out;
  }, []);

  return (
    <>
      {lines.map((pos, i) => (
        <Polyline
          key={i}
          positions={pos}
          pathOptions={{
            color: "rgba(255, 255, 255, 0.08)",
            weight: 1,
            interactive: false,
          }}
        />
      ))}
    </>
  );
}

function MapController({ center, zoom }) {
  const map = useMap();

  useEffect(() => {
    if (!center) return;
    map.flyTo(center, zoom, { animate: true, duration: 1.5 });
  }, [center, zoom, map]);

  return null;
}

const getAQIColor = (aqi) => {
  if (aqi <= 50) return "#00e400";
  if (aqi <= 100) return "#ffff00";
  if (aqi <= 150) return "#ff7e00";
  if (aqi <= 200) return "#ff0000";
  if (aqi <= 300) return "#8f3f97";
  return "#7e0023";
};

const getAQILabel = (aqi) => {
  if (aqi <= 50) return "Good";
  if (aqi <= 100) return "Moderate";
  if (aqi <= 150) return "Unhealthy for Sensitive Groups";
  if (aqi <= 200) return "Unhealthy";
  if (aqi <= 300) return "Very Unhealthy";
  return "Hazardous";
};

const getHealthAdvice = (aqi) => {
  if (aqi <= 50) return "Air quality is ideal for outdoor activities.";
  if (aqi <= 100) return "Air quality is acceptable; sensitive individuals should monitor symptoms.";
  if (aqi <= 150) return "Members of sensitive groups may experience respiratory effects.";
  if (aqi <= 200) return "Everyone should reduce prolonged outdoor exertion.";
  if (aqi <= 300) return "Health alert: avoid prolonged outdoor physical activity.";
  return "Emergency conditions: avoid all outdoor exertion.";
};

const isPointInIndia = (lat, lon) =>
  lat >= 6.5 && lat <= 37.5 && lon >= 68.1 && lon <= 97.4;

export default function PollutionHeatmap({ externalLocation, onLocationSelect }) {
  const navigate = useNavigate();

  const [location, setLocation] = useState(externalLocation || null);
  const [center, setCenter] = useState(INDIA_CENTER);
  const [zoom, setZoom] = useState(5);
  const [isPanelOpen, setIsPanelOpen] = useState(true);
  const [lastSync, setLastSync] = useState(new Date());
  const [pollutantData, setPollutantData] = useState(null);
  const [aqi, setAqi] = useState(null);
  const [stationError, setStationError] = useState(null);
  const [stations, setStations] = useState([]);
  const [loadingStations, setLoadingStations] = useState(false);
  const [syncError, setSyncError] = useState(null);

  const activeLocation = externalLocation || location;

  const loadData = async () => {
    try {
      setLoadingStations(true);
      setSyncError(null);
      const mapData = await fetchMapData();
      setStations(mapData);
      setLastSync(new Date());
    } catch (err) {
      console.error("Data sync failed:", err);
      setSyncError(err.message || "Unable to load live station map.");
    } finally {
      setLoadingStations(false);
    }
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 5 * 60 * 1000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (!activeLocation) return;
    let cancelled = false;

    const loadAQI = async () => {
      setStationError(null);
      try {
        const data = await fetchAQI(activeLocation.lat, activeLocation.lon);
        if (cancelled) return;
        setAqi(data.aqi);
        const pol = data.pollutants || {};
        setPollutantData({
          pm25: pol.pm25 ?? data.pm25 ?? null,
          pm10: pol.pm10 ?? data.pm10 ?? null,
          no2: pol.no2 ?? data.no2 ?? null,
          o3: pol.o3 ?? data.o3 ?? null,
          so2: pol.so2 ?? data.so2 ?? null,
          co: pol.co ?? data.co ?? null,
        });
      } catch (err) {
        if (!cancelled) {
          console.error("AQI fetch failed:", err);
          setStationError("Live station telemetry unavailable for this point.");
        }
      }
    };

    loadAQI();
    return () => {
      cancelled = true;
    };
  }, [activeLocation]);

  const handleLocationSelect = (loc) => {
    setLocation(loc);
    setCenter([loc.lat, loc.lon]);
    setZoom(11);
    setIsPanelOpen(true);
    if (onLocationSelect) onLocationSelect(loc);
  };

  const handleZoomPreset = (type) => {
    if (type === "country") {
      setCenter(INDIA_CENTER);
      setZoom(5);
      return;
    }
    if (!activeLocation) return;
    const locCenter = [activeLocation.lat, activeLocation.lon];
    if (type === "city") {
      setCenter(locCenter);
      setZoom(10);
    } else if (type === "region") {
      setCenter(locCenter);
      setZoom(7);
    }
  };

  const indiaStations = useMemo(
    () =>
      stations.filter(
        (s) => s.lat != null && s.lon != null && s.aqi != null && isPointInIndia(s.lat, s.lon)
      ),
    [stations]
  );

  const heatmapPoints = useMemo(
    () =>
      indiaStations.map((s) => ({
        lat: s.lat,
        lng: s.lon,
        value: Math.min(s.aqi, 500),
      })),
    [indiaStations]
  );

  const heatmapOptions = useMemo(
    () => ({
      radius: 40,
      blur: 30,
      max: 220,
      minOpacity: 0.45,
      gradient: {
        0.1: "#3fb5af",
        0.3: "#00e400",
        0.5: "#ffff00",
        0.7: "#ff7e00",
        0.9: "#ff0000",
        1.0: "#7e0023",
      },
    }),
    []
  );

  const POLLUTANT_MAP = {
    pm25: { name: "PM2.5", unit: "µg/m³", icon: Droplets },
    pm10: { name: "PM10", unit: "µg/m³", icon: Wind },
    no2: { name: "NO₂", unit: "ppb", icon: CloudRain },
    o3: { name: "O₃", unit: "ppb", icon: Wind },
    so2: { name: "SO₂", unit: "ppb", icon: Droplets },
    co: { name: "CO", unit: "ppm", icon: Activity },
  };

  const measuredPollutants = pollutantData
    ? Object.entries(pollutantData)
        .filter(([key, value]) => value != null && POLLUTANT_MAP[key])
        .map(([key, value]) => ({ ...POLLUTANT_MAP[key], key, value }))
    : [];

  const healthAdvice = aqi != null ? getHealthAdvice(aqi) : "Select a city or station to view live air quality guidance.";
  const displayCenter = activeLocation ? [activeLocation.lat, activeLocation.lon] : center;
  const displayZoom = activeLocation && externalLocation ? 10 : zoom;

  return (
    <div className="relative w-full h-full min-h-[520px] bg-[#101525] rounded-[2rem] border border-[#384358]/20 shadow-2xl overflow-hidden group/map-section ring-1 ring-[#384358]/10">
      <MapContainer
        center={displayCenter}
        zoom={displayZoom}
        minZoom={4}
        maxBounds={INDIA_BOUNDS}
        maxBoundsViscosity={1.0}
        zoomControl={false}
        style={{ height: "100%", width: "100%" }}
        className="z-0"
      >
        <TileLayer
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          attribution="&copy; CARTO"
        />

        <GridLines />

        <TileLayer
          url={`${API_BASE_URL}/api/v1/realtime-aqi/tiles/{z}/{x}/{y}.png`}
          attribution="&copy; World Air Quality Index Project"
          opacity={0.65}
          zIndex={10}
        />

        <MapController center={displayCenter} zoom={displayZoom} />

        {/* Real WAQI Station Markers */}
        {indiaStations.map((st, idx) => (
          <CircleMarker
            key={st.uid ?? `${st.lat}-${st.lon}-${idx}`}
            center={[st.lat, st.lon]}
            radius={4}
            pathOptions={{
              fillColor: getAQIColor(st.aqi),
              fillOpacity: 0.85,
              color: "#101525",
              weight: 1,
            }}
            eventHandlers={{
              click: () =>
                handleLocationSelect({
                  name: st.station.split(",")[0].trim(),
                  lat: st.lat,
                  lon: st.lon,
                }),
            }}
          >
            <Tooltip direction="top" offset={[0, -4]} opacity={0.95}>
              <div className="text-[11px] font-bold">
                <span>{st.station}: </span>
                <span>{st.aqi} AQI</span>
              </div>
            </Tooltip>
          </CircleMarker>
        ))}

        {/* Selection Aura */}
        {activeLocation && (
          <>
            <Circle
              center={[activeLocation.lat, activeLocation.lon]}
              radius={30000}
              pathOptions={{
                fillColor: getAQIColor(aqi || 100),
                fillOpacity: 0.1,
                stroke: true,
                color: getAQIColor(aqi || 100),
                weight: 1,
                dashArray: "5, 10",
                opacity: 0.3,
              }}
            />
            <Circle
              center={[activeLocation.lat, activeLocation.lon]}
              radius={zoom > 8 ? 5000 : 8000}
              pathOptions={{
                color: getAQIColor(aqi || 100),
                weight: 2,
                fill: true,
                fillColor: getAQIColor(aqi || 100),
                fillOpacity: 0.2,
                dashArray: "10, 10",
                opacity: 0.8,
              }}
            />
            <CircleMarker
              center={[activeLocation.lat, activeLocation.lon]}
              radius={zoom > 10 ? 10 : 6}
              pathOptions={{
                fillColor: getAQIColor(aqi || 100),
                fillOpacity: 1,
                color: "#fff",
                weight: 2,
              }}
            />
          </>
        )}

        {heatmapPoints.length > 0 && (
          <HeatmapLayer points={heatmapPoints} options={heatmapOptions} />
        )}
      </MapContainer>

      {/* Top-Left Search */}
      <div className="absolute top-5 left-5 z-[1000] w-[calc(100%-2.5rem)] max-w-[340px]">
        <div className="glass-panel p-1 rounded-2xl border border-[#384358]/30 shadow-2xl transition-all duration-300 focus-within:border-[#B51A2B]/50 hover:border-white/20">
          <LocationSearch onSelect={handleLocationSelect} />
        </div>
      </div>

      {/* Selected Station Card */}
      {activeLocation && (
        <div
          className={`absolute top-[90px] left-5 z-[900] transition-all duration-500 ease-in-out ${
            isPanelOpen ? "translate-x-0 opacity-100" : "-translate-x-[120%] opacity-0 pointer-events-none"
          }`}
        >
          <div className="w-[330px] sm:w-[350px] glass-panel rounded-[2rem] border border-[#384358]/30 shadow-2xl backdrop-blur-3xl bg-[#101525]/95 p-6 space-y-5">
            <div className="flex justify-between items-start">
              <div className="space-y-1 min-w-0">
                <p className="text-[10px] font-black uppercase text-[#9BA3AF] tracking-widest flex items-center gap-2">
                  <MapPin size={10} className="text-[#B51A2B]" /> Current Station
                </p>
                <h3 className="text-xl font-black text-[#FFA586] leading-tight truncate">{activeLocation.name}</h3>
                <p className="text-[#9BA3AF] text-[10px] font-medium uppercase tracking-wider">
                  Regional Air Intelligence
                </p>
              </div>
              <button
                onClick={() => setIsPanelOpen(false)}
                className="p-2 rounded-xl bg-white/5 hover:bg-white/10 transition-colors shrink-0"
                title="Close Panel"
              >
                <X size={16} className="text-slate-400" />
              </button>
            </div>

            {stationError ? (
              <div className="p-3 rounded-xl bg-orange-500/10 border border-orange-500/20 text-xs text-orange-300">
                {stationError}
              </div>
            ) : (
              <div className="flex items-center justify-between gap-4 py-4 border-y border-[#384358]/15">
                <div className="space-y-1">
                  <span className="text-5xl font-black text-[#FFA586] leading-none tracking-tighter">
                    {aqi ?? "--"}
                  </span>
                  <p className="text-[10px] font-bold text-[#9BA3AF] uppercase tracking-widest">US-EPA Index</p>
                </div>
                <div className="flex flex-col gap-2 flex-1">
                  <div
                    className="px-3 py-1.5 rounded-xl text-[10px] font-black uppercase text-center border tracking-wider"
                    style={{
                      backgroundColor: `${getAQIColor(aqi ?? 0)}20`,
                      borderColor: `${getAQIColor(aqi ?? 0)}40`,
                      color: getAQIColor(aqi ?? 0),
                    }}
                  >
                    {aqi != null ? getAQILabel(aqi) : "Loading..."}
                  </div>
                  <div className="w-full bg-[#101525]/80 h-1.5 rounded-full overflow-hidden">
                    <div
                      className="h-full transition-all duration-700"
                      style={{
                        width: `${Math.min(100, ((aqi ?? 0) / 300) * 100)}%`,
                        backgroundColor: getAQIColor(aqi ?? 0),
                      }}
                    />
                  </div>
                </div>
              </div>
            )}

            {measuredPollutants.length > 0 && (
              <div className="grid grid-cols-3 gap-2">
                {measuredPollutants.slice(0, 6).map((p) => (
                  <div
                    key={p.key}
                    className="px-2.5 py-2 rounded-xl bg-[#242F49]/60 border border-[#384358]/20 text-center"
                  >
                    <p className="text-[9px] font-black text-[#9BA3AF] uppercase">{p.name}</p>
                    <p className="text-xs font-black text-[#FFA586]">{p.value}</p>
                  </div>
                ))}
              </div>
            )}

            <div className="p-4 rounded-2xl bg-gradient-to-br from-[#B51A2B]/10 via-[#541A2B]/5 to-transparent border border-[#B51A2B]/20">
              <div className="flex items-center gap-2 mb-1.5">
                <Activity size={12} className="text-[#B51A2B] animate-pulse" />
                <span className="text-[10px] font-black uppercase text-[#B51A2B] tracking-widest">Health Note</span>
              </div>
              <p className="text-xs text-[#FFA586] leading-relaxed italic mb-3">&ldquo;{healthAdvice}&rdquo;</p>

              <button
                onClick={() => navigate("/dashboard", { state: { selectedLocation: activeLocation } })}
                className="w-full py-2.5 bg-[#B51A2B]/15 hover:bg-[#B51A2B]/25 border border-[#B51A2B]/30 rounded-xl text-[#FFA586] text-[10px] font-black uppercase tracking-[0.2em] transition-all flex items-center justify-center gap-2"
              >
                Get Detailed Analysis
                <ChevronRight size={12} />
              </button>
            </div>
          </div>
        </div>
      )}

      {activeLocation && !isPanelOpen && (
        <button
          onClick={() => setIsPanelOpen(true)}
          aria-label="Open station details"
          className="absolute top-24 left-5 z-[1000] p-3.5 bg-[#101525]/90 backdrop-blur-xl border border-[#384358]/30 rounded-2xl text-[#B51A2B] hover:scale-105 transition-all shadow-2xl"
        >
          <ChevronRight size={18} />
        </button>
      )}

      {/* Bottom-Left Status */}
      <div className="absolute bottom-5 left-5 z-[400]">
        <div className="flex items-center gap-3 px-4 py-2 rounded-full bg-[#101525]/90 backdrop-blur-xl border border-[#384358]/20 shadow-2xl">
          <div className={`w-2 h-2 rounded-full ${syncError ? "bg-orange-400" : "bg-[#B51A2B] animate-pulse"}`} />
          <span className="text-[10px] font-bold text-[#FFA586] uppercase tracking-[0.15em]">
            {syncError ? "Sync Issue" : `AeroGrid Live (${indiaStations.length})`}
          </span>
          <div className="w-[1px] h-3 bg-[#384358]/30 hidden sm:block" />
          <span className="text-[10px] font-bold text-[#9BA3AF] uppercase hidden sm:inline">
            {lastSync.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
          </span>
        </div>
      </div>

      {/* Bottom-Right Controls */}
      <div className="absolute bottom-5 right-5 z-[400] hidden sm:flex flex-col items-end gap-4">
        <div className="flex bg-slate-900/70 backdrop-blur-2xl p-1 rounded-2xl border border-white/10 shadow-2xl">
          {[
            { id: "city", icon: Maximize, label: "City" },
            { id: "region", icon: ZoomIn, label: "Region" },
            { id: "country", icon: Globe, label: "Nation" },
          ].map((btn) => (
            <button
              key={btn.id}
              onClick={() => handleZoomPreset(btn.id)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-[#9BA3AF] hover:text-[#FFA586] hover:bg-[#B51A2B]/10 transition-all"
            >
              <btn.icon size={14} />
              <span className="text-[10px] font-bold uppercase tracking-wider">{btn.label}</span>
            </button>
          ))}
        </div>

        <div className="glass-panel p-4 rounded-2xl border border-[#384358]/20 backdrop-blur-3xl shadow-2xl w-52 space-y-2.5">
          <div className="flex justify-between items-center">
            <p className="text-[9px] font-black uppercase text-[#9BA3AF] tracking-widest">Air Spectrum</p>
            <div className="w-1.5 h-1.5 rounded-full bg-[#B51A2B] animate-pulse" />
          </div>
          <div className="flex h-1.5 w-full rounded-full overflow-hidden bg-[#101525]/60">
            {["#00e400", "#ffff00", "#ff7e00", "#ff0000", "#8f3f97"].map((c, i) => (
              <div key={i} className="flex-1 h-full" style={{ backgroundColor: c }} />
            ))}
          </div>
          <div className="flex justify-between text-[8px] text-[#9BA3AF] font-bold uppercase tracking-wider">
            <span>Good</span>
            <span>Moderate</span>
            <span>Severe</span>
          </div>
        </div>
      </div>

      {loadingStations && (
        <div className="absolute inset-0 z-[2000] bg-[#101525]/70 backdrop-blur-xl flex items-center justify-center">
          <div className="flex flex-col items-center gap-6">
            <div className="relative">
              <div className="w-20 h-20 border-2 border-[#B51A2B]/10 border-t-[#B51A2B] rounded-full animate-spin" />
              <div className="absolute inset-0 flex items-center justify-center">
                <Globe className="text-[#B51A2B] w-7 h-7 animate-pulse" />
              </div>
            </div>
            <div className="text-center space-y-1">
              <span className="text-[#FFA586] text-base font-black tracking-[0.35em] uppercase block">AeroGrid Sync</span>
              <span className="text-[#B51A2B] text-[10px] font-black uppercase tracking-widest">
                Loading India Stations
              </span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
