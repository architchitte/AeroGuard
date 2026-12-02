import { useState, useEffect, useCallback } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  Shield,
  AlertTriangle,
  Heart,
  Activity,
  Users,
  Info,
  MapPin,
  ArrowLeft,
  Clock,
  Sparkles,
} from "lucide-react";
import { getHealthRisk } from "../api/healthRiskService";
import { useForecast6h } from "../hooks/forcast6h.js";
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import axios from "axios";
import { API_BASE_URL } from "../api/apiConfig";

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

export function HealthRisk() {
  const location = useLocation();
  const navigate = useNavigate();

  const dashboardLocation = location.state?.location || null;
  const dashboardAqi = location.state?.aqi ?? null;

  const [selectedPersona, setSelectedPersona] = useState("General Public");
  const [healthData, setHealthData] = useState(null);
  const [aqiData, setAqiData] = useState(
    dashboardAqi != null ? { aqi: dashboardAqi, category: location.state?.category || getAQILabel(dashboardAqi) } : null
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [searchInput, setSearchInput] = useState("");
  const [activeLocation, setActiveLocation] = useState(dashboardLocation);

  const { forecast6h, loading: forecastLoading } = useForecast6h(
    activeLocation ? { name: activeLocation } : null
  );

  const personas = [
    { id: "General Public", label: "General Public", icon: Users },
    { id: "Children / Elderly", label: "Children / Elderly", icon: Heart },
    { id: "Outdoor Workers / Athletes", label: "Athletes", icon: Activity },
    { id: "Elderly", label: "Elderly Focus", icon: Shield },
  ];

  useEffect(() => {
    window.scrollTo(0, 0);
  }, []);

  useEffect(() => {
    if (!activeLocation || dashboardAqi != null) return;
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const resp = await axios.get(
          `${API_BASE_URL}/api/v1/realtime-aqi/city/${encodeURIComponent(activeLocation)}`
        );
        if (cancelled) return;
        if (resp.data?.status === "success" && resp.data?.data) {
          setAqiData(resp.data.data);
        } else {
          setError("Failed to fetch AQI data");
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err?.response?.data?.detail ||
              "Unable to fetch live AQI data for this city. Please verify the city name."
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [activeLocation, dashboardAqi]);

  const fetchHealthRisk = useCallback(async () => {
    if (aqiData?.aqi == null) return;
    setLoading(true);
    setError(null);
    try {
      const pollutant = aqiData.dominant_pollutant ? String(aqiData.dominant_pollutant).toUpperCase() : "PM2.5";
      const data = await getHealthRisk(
        aqiData.aqi,
        activeLocation || "Unknown",
        pollutant,
        selectedPersona
      );
      if (data?.health_assessment || data?.recommendations || data?.persona_advice) {
        setHealthData(data);
      } else {
        setError("Failed to fetch health risk assessment");
      }
    } catch {
      setError("Unable to complete health assessment. Please try again.");
    } finally {
      setLoading(false);
    }
  }, [aqiData, activeLocation, selectedPersona]);

  useEffect(() => {
    if (aqiData?.aqi != null) {
      fetchHealthRisk();
    }
  }, [aqiData?.aqi, fetchHealthRisk]);

  const riskColor = (r) => {
    switch (r?.toLowerCase()) {
      case "low":
        return "from-[#B51A2B] to-[#541A2B]";
      case "moderate":
        return "from-orange-400 to-orange-600";
      case "high":
        return "from-red-500 to-red-700";
      case "hazardous":
        return "from-red-700 to-purple-900";
      default:
        return "from-[#384358] to-[#101525]";
    }
  };

  return (
    <div className="min-h-screen bg-[#101525] relative overflow-hidden font-sans">
      <nav className="fixed top-4 left-1/2 -translate-x-1/2 z-50 w-[95%] max-w-6xl h-14 sm:h-16 rounded-2xl bg-[#101525]/80 backdrop-blur-2xl border border-[#384358]/20 flex items-center justify-between px-4 sm:px-8 shadow-2xl transition-all duration-300 pointer-events-auto">
        <div className="flex items-center gap-2 sm:gap-3 group cursor-pointer" onClick={() => navigate("/")}>
          <div className="w-7 h-7 sm:w-8 sm:h-8 rounded-lg bg-gradient-to-br from-[#B51A2B] to-[#FFA586] flex items-center justify-center shadow-lg shadow-[#B51A2B]/20">
            <span className="text-xs sm:text-sm">🌍</span>
          </div>
          <span className="font-black text-base sm:text-lg text-[#FFA586] tracking-tighter">
            AeroGuard<span className="text-[#B51A2B] animate-pulse">.ai</span>
          </span>
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <button
            onClick={() => navigate("/dashboard")}
            className="px-3 sm:px-6 py-2 sm:py-2.5 rounded-xl bg-[#242F49] border border-[#384358]/40 text-[#FFA586] text-[9px] sm:text-[10px] font-black uppercase tracking-widest hover:border-[#B51A2B]/50 transition-all flex items-center gap-1.5 sm:gap-2 active:scale-95"
          >
            <ArrowLeft size={11} /> <span className="hidden sm:inline">Return</span> Dashboard
          </button>
        </div>
      </nav>

      <div className="absolute top-[-10%] right-[-10%] w-[40%] h-[40%] bg-[#B51A2B]/10 blur-[120px] rounded-full pointer-events-none" />
      <div className="absolute bottom-[20%] left-[-5%] w-[30%] h-[30%] bg-[#541A2B]/10 blur-[100px] rounded-full pointer-events-none" />

      <div className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 pt-24 pb-12 space-y-8 sm:space-y-12">
        <header className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4 sm:gap-6">
          <div className="flex items-center gap-3 sm:gap-4">
            <button
              onClick={() => navigate("/dashboard")}
              className="p-2.5 sm:p-3 rounded-2xl glass-panel hover:border-[#B51A2B]/40 hover:bg-[#B51A2B]/5 transition-all group"
            >
              <ArrowLeft className="w-4 h-4 sm:w-5 sm:h-5 text-[#FFA586] group-hover:-translate-x-1 transition-transform" />
            </button>
            <div className="space-y-1">
              <h1 className="text-3xl sm:text-4xl font-black text-glow tracking-tight text-white flex items-center gap-3">
                Health <span className="text-gradient">Guard</span>
              </h1>
              <p className="text-[#9BA3AF] text-xs sm:text-sm font-medium tracking-wide flex items-center gap-2">
                <Sparkles className="w-3 h-3 sm:w-3.5 sm:h-3.5 text-[#B51A2B]" />
                Preventive US-EPA environmental risk guidance by demographic profile
              </p>
            </div>
          </div>
        </header>

        {!activeLocation && (
          <div className="max-w-2xl mx-auto py-12">
            <div className="glass-card rounded-[3rem] p-8 sm:p-12 text-center space-y-8 border-[#384358]/20 shadow-2xl">
              <div className="relative w-24 h-24 mx-auto">
                <div className="absolute inset-0 bg-[#B51A2B]/20 blur-2xl rounded-full animate-pulse" />
                <div className="relative z-10 w-full h-full rounded-3xl bg-gradient-to-br from-[#B51A2B] to-[#541A2B] flex items-center justify-center shadow-2xl">
                  <MapPin className="w-10 h-10 text-white" />
                </div>
              </div>
              <div className="space-y-3">
                <h2 className="text-3xl font-black text-white">Identify Your Location</h2>
                <p className="text-[#9BA3AF] text-base leading-relaxed">
                  Synchronize with the nearest monitoring station to view tailored preventive guidance.
                </p>
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (searchInput.trim()) setActiveLocation(searchInput.trim());
                }}
                className="relative group"
              >
                <input
                  type="text"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Enter Indian city (e.g. Delhi, Mumbai)..."
                  className="w-full pl-6 pr-36 py-5 rounded-2xl bg-[#101525] border border-[#384358]/40 text-white text-base sm:text-lg font-medium focus:outline-none focus:border-[#B51A2B]/60 transition-all placeholder:text-[#384358]"
                />
                <button
                  type="submit"
                  disabled={!searchInput.trim()}
                  className="absolute right-2 top-2 bottom-2 px-6 sm:px-8 bg-[#B51A2B] hover:bg-[#B51A2B]/90 disabled:opacity-40 text-white font-black text-sm rounded-xl transition-all shadow-lg active:scale-95"
                >
                  Synchronize
                </button>
              </form>

              <div className="pt-8 border-t border-[#384358]/10">
                <p className="text-[10px] text-[#9BA3AF] uppercase tracking-[0.3em] font-black mb-4">
                  Quick Access Centers
                </p>
                <div className="flex flex-wrap justify-center gap-3">
                  {["Delhi", "Mumbai", "Bangalore", "Chennai"].map((city) => (
                    <button
                      key={city}
                      onClick={() => setActiveLocation(city)}
                      className="px-6 py-2.5 rounded-xl glass-panel hover:border-[#B51A2B]/40 text-xs font-bold text-[#FFA586] transition-all hover:bg-[#B51A2B]/5"
                    >
                      {city}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {activeLocation && (
          <div className="space-y-10">
            {/* Medical Guidance Distinction Banner */}
            <div className="p-4 rounded-2xl bg-[#242F49]/60 border border-[#384358]/40 flex items-start gap-3">
              <Info className="w-4 h-4 text-[#FFA586] shrink-0 mt-0.5" />
              <p className="text-xs text-[#9BA3AF] leading-relaxed">
                <strong className="text-[#FFA586]">General Environmental Guidance Only:</strong> Recommendations are
                computed from US-EPA AQI breakpoints and live pollutant readings. They do not constitute medical diagnosis
                or clinical treatment advice; consult a licensed physician if you experience respiratory symptoms.
              </p>
            </div>

            {/* HERO STATS */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-stretch">
              <div className="lg:col-span-12 xl:col-span-8 group">
                <div className="h-full glass-card rounded-[2rem] sm:rounded-[3rem] p-6 sm:p-10 flex flex-col sm:flex-row items-center gap-6 sm:gap-12 relative overflow-hidden border-[#384358]/20 shadow-2xl">
                  <div className="relative flex-shrink-0">
                    <div className="w-36 h-36 sm:w-48 sm:h-48 rounded-full border-[8px] sm:border-[10px] border-[#384358]/20 flex items-center justify-center relative">
                      <div
                        className="absolute inset-[-10px] rounded-full border-[10px] border-transparent transition-all duration-1000"
                        style={{ borderColor: `${getAQIColor(aqiData?.aqi ?? 0)}60` }}
                      />
                      <div className="text-center">
                        <p className="text-4xl sm:text-6xl font-black text-white tracking-tighter leading-none">
                          {aqiData?.aqi ?? "--"}
                        </p>
                        <p className="text-[9px] sm:text-[10px] font-black text-[#9BA3AF] uppercase tracking-[0.2em] mt-2">
                          AQI Score
                        </p>
                      </div>
                    </div>
                  </div>

                  <div className="flex-1 space-y-4 relative z-10 w-full text-center sm:text-left">
                    <div className="space-y-2">
                      <div className="flex items-center gap-2 justify-center sm:justify-start">
                        <MapPin size={14} className="text-[#B51A2B]" />
                        <span className="text-[11px] font-black uppercase text-[#B51A2B] tracking-[0.2em]">
                          Atmospheric Node
                        </span>
                      </div>
                      <h2 className="text-3xl sm:text-5xl font-black text-white tracking-tight leading-none">
                        {activeLocation}
                      </h2>
                      <div
                        className="inline-block px-4 py-1.5 rounded-full text-[10px] font-black uppercase tracking-widest border"
                        style={{
                          backgroundColor: `${getAQIColor(aqiData?.aqi ?? 0)}15`,
                          borderColor: `${getAQIColor(aqiData?.aqi ?? 0)}40`,
                          color: getAQIColor(aqiData?.aqi ?? 0),
                        }}
                      >
                        {aqiData?.category || (aqiData?.aqi != null ? getAQILabel(aqiData.aqi) : "Analyzing...")}
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-6 pt-6 border-t border-[#384358]/15">
                      <div className="space-y-1">
                        <p className="text-[10px] font-bold text-[#9BA3AF] uppercase tracking-widest">Last Verified</p>
                        <p className="text-sm font-black text-white tracking-tight">{new Date().toLocaleTimeString()}</p>
                      </div>
                      <div className="space-y-1">
                        <p className="text-[10px] font-bold text-[#9BA3AF] uppercase tracking-widest">Standard</p>
                        <p className="text-sm font-black text-white tracking-tight">US-EPA AQI</p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="lg:col-span-12 xl:col-span-4 flex flex-col gap-6">
                <div className="glass-panel p-8 rounded-[2.5rem] flex-1 flex flex-col justify-center space-y-6 border-[#384358]/20 shadow-xl">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-black text-white uppercase tracking-[0.3em]">Select Persona</h3>
                    <Users size={16} className="text-[#B51A2B]" />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    {personas.map((p) => {
                      const IconComp = p.icon;
                      const isActive = selectedPersona === p.id;
                      return (
                        <button
                          key={p.id}
                          onClick={() => setSelectedPersona(p.id)}
                          className={`flex flex-col items-center justify-center p-4 rounded-[1.5rem] border-2 transition-all ${
                            isActive
                              ? "border-[#B51A2B] bg-[#B51A2B]/10 shadow-lg scale-[1.02]"
                              : "border-[#384358]/20 bg-[#101525] hover:border-[#384358]/50"
                          }`}
                        >
                          <IconComp size={20} className={`${isActive ? "text-[#B51A2B]" : "text-[#384358]"} mb-2`} />
                          <span className={`text-[10px] font-black uppercase tracking-wider text-center ${isActive ? "text-white" : "text-[#9BA3AF]"}`}>
                            {p.label}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>

            {error ? (
              <div className="glass-card rounded-[2.5rem] p-12 border-red-500/20 bg-red-500/5 text-center space-y-4">
                <AlertTriangle className="w-12 h-12 text-red-500 mx-auto mb-2" />
                <h3 className="text-2xl font-black text-white">Assessment Unavailable</h3>
                <p className="text-red-400 font-medium max-w-lg mx-auto leading-relaxed">{error}</p>
                <button
                  onClick={() => setActiveLocation(null)}
                  className="mt-4 px-8 py-3 bg-[#B51A2B] text-white font-black rounded-xl hover:bg-[#B51A2B]/80 transition-all"
                >
                  Choose Another City
                </button>
              </div>
            ) : loading ? (
              <div className="glass-card rounded-[2.5rem] p-20 text-center space-y-6 shadow-2xl">
                <div className="w-20 h-20 border-[6px] border-[#384358]/20 border-t-[#B51A2B] rounded-full animate-spin mx-auto" />
                <h3 className="text-xl font-black text-white uppercase tracking-[0.2em]">Evaluating Risk Profile</h3>
              </div>
            ) : healthData ? (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
                <div className="lg:col-span-12 xl:col-span-4 space-y-6">
                  <div className="glass-card rounded-[3rem] p-8 relative overflow-hidden group border-[#384358]/20 shadow-2xl">
                    <div className={`absolute inset-0 bg-gradient-to-br ${riskColor(healthData.aqi?.risk_level)} opacity-5`} />
                    <div className="relative z-10 space-y-6">
                      <div className="flex items-center justify-between">
                        <div className="p-4 rounded-2xl bg-white/5 border border-white/10">
                          {healthData.aqi?.risk_level?.toLowerCase() === "low" ? (
                            <Shield className="w-6 h-6 text-[#B51A2B]" />
                          ) : healthData.aqi?.risk_level?.toLowerCase() === "moderate" ? (
                            <Info className="w-6 h-6 text-orange-400" />
                          ) : (
                            <AlertTriangle className="w-6 h-6 text-red-500" />
                          )}
                        </div>
                        <div className="text-right">
                          <p className="text-[10px] font-black text-[#9BA3AF] uppercase tracking-[0.2em]">Risk Potential</p>
                          <p className="text-lg font-black text-white uppercase">{healthData.aqi?.risk_level} LEVEL</p>
                        </div>
                      </div>

                      <div className="space-y-2">
                        <h3 className="text-3xl font-black text-glow text-white tracking-tighter leading-none">
                          {healthData.aqi?.category}
                        </h3>
                        <p className="text-sm font-medium text-[#9BA3AF] leading-relaxed">
                          Evaluated as <span className="text-white font-black">{healthData.aqi?.category?.toLowerCase()}</span> for {selectedPersona}.
                        </p>
                      </div>

                      <div className="pt-6 space-y-4 border-t border-[#384358]/20">
                        <div className="flex items-center justify-between">
                          <span className="text-[10px] font-bold text-[#9BA3AF] uppercase tracking-[0.1em]">Primary Driver</span>
                          <span className="px-3 py-1 rounded-lg bg-[#B51A2B]/10 border border-[#B51A2B]/20 text-[10px] font-black text-[#B51A2B] uppercase">
                            {healthData.aqi?.primary_pollutant}
                          </span>
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-[10px] font-bold text-[#9BA3AF] uppercase tracking-[0.1em]">Engine</span>
                          <span className="text-[10px] font-black text-white uppercase tracking-wider">{healthData.model_source}</span>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* 6-Hour Outlook Mini Chart */}
                  {!forecastLoading && forecast6h.length > 0 && (
                    <div className="glass-card rounded-[2rem] p-6 border-[#384358]/20 space-y-3">
                      <p className="text-[10px] font-black uppercase text-[#9BA3AF] tracking-widest">
                        6-Hour Exposure Outlook
                      </p>
                      <div className="h-32">
                        <ResponsiveContainer width="100%" height="100%">
                          <AreaChart data={forecast6h} margin={{ top: 5, right: 5, left: -24, bottom: 0 }}>
                            <XAxis dataKey="hour" tick={{ fill: "#9BA3AF", fontSize: 9 }} axisLine={false} tickLine={false} />
                            <YAxis tick={{ fill: "#9BA3AF", fontSize: 9 }} axisLine={false} tickLine={false} />
                            <Tooltip />
                            <Area type="monotone" dataKey="aqi" stroke="#B51A2B" fill="#B51A2B33" strokeWidth={2} />
                          </AreaChart>
                        </ResponsiveContainer>
                      </div>
                    </div>
                  )}
                </div>

                <div className="lg:col-span-12 xl:col-span-8 space-y-8">
                  <div className="glass-card rounded-[3rem] p-8 sm:p-10 space-y-6 border-[#384358]/20 shadow-2xl">
                    <div className="flex items-center gap-4">
                      <div className="w-12 h-12 rounded-2xl bg-[#B51A2B]/10 flex items-center justify-center border border-[#B51A2B]/20">
                        <Activity className="w-6 h-6 text-[#B51A2B]" />
                      </div>
                      <h3 className="text-2xl font-black text-white">Environmental Exposure Assessment</h3>
                    </div>

                    <p className="text-base text-[#9BA3AF] leading-relaxed font-medium">
                      {healthData.health_assessment?.description}
                    </p>

                    {healthData.health_assessment?.cautionary_statement && (
                      <div className="p-5 rounded-2xl bg-orange-500/5 border border-orange-500/20 flex gap-4">
                        <AlertTriangle className="w-6 h-6 text-orange-400 shrink-0" />
                        <p className="text-sm text-orange-200 font-medium leading-relaxed">
                          <span className="text-orange-400 font-black uppercase text-[10px] block tracking-[0.2em] mb-1">
                            Preventive Caution
                          </span>
                          {healthData.health_assessment.cautionary_statement}
                        </p>
                      </div>
                    )}

                    {healthData.health_assessment?.health_implications?.length > 0 && (
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        {healthData.health_assessment.health_implications.map((imp, i) => (
                          <div key={i} className="flex gap-4 p-4 rounded-2xl bg-white/5 border border-white/5">
                            <div className="w-2 h-2 rounded-full bg-[#B51A2B] mt-1.5 shrink-0" />
                            <span className="text-xs text-white font-medium leading-relaxed">{imp}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    {healthData.persona_advice?.advice?.length > 0 && (
                      <div className="md:col-span-2 glass-card p-8 rounded-[2.5rem] border-[#B51A2B]/20 bg-gradient-to-br from-[#B51A2B]/5 to-transparent space-y-4">
                        <p className="text-[10px] font-black text-[#B51A2B] uppercase tracking-[0.3em]">
                          Persona-Specific Preventive Actions ({selectedPersona})
                        </p>
                        <ul className="space-y-3">
                          {healthData.persona_advice.advice.map((item, idx) => (
                            <li key={idx} className="flex gap-3 items-start text-base font-bold text-white">
                              <span className="text-[#B51A2B]">•</span>
                              <span>{item}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    <div className="glass-card p-8 rounded-[2.5rem] border-[#384358]/20">
                      <div className="flex items-center gap-3 mb-4">
                        <Shield className="w-5 h-5 text-[#B51A2B]" />
                        <h4 className="text-xs font-black text-white uppercase tracking-widest">General Precautions</h4>
                      </div>
                      <p className="text-sm text-[#9BA3AF] leading-relaxed font-medium">
                        {healthData.recommendations?.general_advice}
                      </p>
                    </div>

                    <div className="glass-card p-8 rounded-[2.5rem] border-[#384358]/20">
                      <div className="flex items-center gap-3 mb-4">
                        <AlertTriangle className="w-5 h-5 text-orange-400" />
                        <h4 className="text-xs font-black text-white uppercase tracking-widest">Protective Measures</h4>
                      </div>
                      <ul className="space-y-3">
                        {healthData.recommendations?.precautions?.map((p, i) => (
                          <li key={i} className="flex gap-3 items-start">
                            <div className="w-1.5 h-1.5 rounded-full bg-[#B51A2B] mt-2 shrink-0" />
                            <span className="text-sm text-white font-medium leading-relaxed">{p}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </div>
              </div>
            ) : null}

            <footer className="pt-8 pb-4">
              <div className="glass-panel py-5 px-8 rounded-[2rem] border-[#384358]/20 flex flex-col md:flex-row items-center justify-between gap-4 shadow-xl">
                <span className="text-[10px] font-bold text-[#9BA3AF] uppercase tracking-wider">
                  {healthData?.disclaimer || "Informational US-EPA preventive guidance only — not medical advice."}
                </span>
                <div className="flex items-center gap-2 shrink-0">
                  <Clock size={12} className="text-[#B51A2B]" />
                  <p className="text-xs font-black text-white tracking-tight">{new Date().toLocaleTimeString()}</p>
                </div>
              </div>
            </footer>
          </div>
        )}
      </div>
    </div>
  );
}

export default HealthRisk;
