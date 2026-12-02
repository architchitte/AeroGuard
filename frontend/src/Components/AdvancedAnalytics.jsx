import React, { useState, useEffect } from "react";
import { AreaChart, Area, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { analyticsService } from "../api/analyticsService";

const AQI_BANDS = [
  { max: 50, emoji: "🟢", color: "#B51A2B" },
  { max: 100, emoji: "🟡", color: "#f59e0b" },
  { max: 200, emoji: "🟠", color: "#f97316" },
  { max: 300, emoji: "🔴", color: "#ef4444" },
  { max: 9999, emoji: "☠️", color: "#a855f7" },
];
const getBand = (aqi) => AQI_BANDS.find((b) => aqi <= b.max) || AQI_BANDS[0];

const AreaTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null;
  const val = payload[0].value;
  if (val == null) return null;
  const b = getBand(val);
  return (
    <div className="bg-[#101525] border border-[#384358]/40 rounded-xl px-3 py-2 text-[10px] shadow-xl backdrop-blur-xl">
      <div className="flex items-center gap-1.5">
        <span className="text-sm">{b.emoji}</span>
        <span className="font-black" style={{ color: b.color }}>
          {typeof val === "number" ? val.toFixed(1) : val}
        </span>
      </div>
      <p className="text-[#9BA3AF]">{payload[0].payload?.date || payload[0].payload?.feature}</p>
    </div>
  );
};

const BarTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-[#101525] border border-[#384358]/40 rounded-xl px-3 py-2 text-[10px] shadow-xl backdrop-blur-xl">
      <p className="text-[#9BA3AF] font-black uppercase">{payload[0].payload?.feature}</p>
      <p className="font-black text-[#FFA586]">{payload[0].value?.toFixed(1)}% share</p>
      {payload[0].payload?.shap_aqi_impact != null && (
        <p className="text-[#9BA3AF]">
          SHAP impact: {payload[0].payload.shap_aqi_impact >= 0 ? "+" : ""}
          {payload[0].payload.shap_aqi_impact} AQI
        </p>
      )}
    </div>
  );
};

export default function AdvancedAnalytics({ location, liveAqi = null }) {
  const cityName = location?.name || "Mumbai";
  const [timeRange, setTimeRange] = useState(14);
  const [historyData, setHistoryData] = useState([]);
  const [historyNote, setHistoryNote] = useState(null);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState(null);
  const [selectedMetric, setSelectedMetric] = useState("aqi");
  const [featureImportance, setFeatureImportance] = useState([]);
  const [pollutantDrivers, setPollutantDrivers] = useState([]);
  const [xaiMethod, setXaiMethod] = useState("XGBoost TreeSHAP");
  const [xaiError, setXaiError] = useState(null);
  const [backendStatus, setBackendStatus] = useState("checking");
  const [activeChart, setActiveChart] = useState("trend");

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setHistoryLoading(true);
      setHistoryError(null);
      try {
        const res = await analyticsService.getHistoricalAnalysis(timeRange, cityName);
        if (cancelled) return;
        setHistoryData(res.rows || []);
        setHistoryNote(res.note || null);

        // Pick a metric that actually has numeric observations in the returned series
        const candidates = ["aqi", "pm25", "pm10", "no2", "o3"];
        const hasValues = (key) => (res.rows || []).some((row) => row[key] != null);
        if (!hasValues(selectedMetric)) {
          const firstValid = candidates.find(hasValues) || "aqi";
          setSelectedMetric(firstValid);
        }
      } catch (err) {
        if (!cancelled) {
          setHistoryData([]);
          setHistoryError(err.message || "Historical observations unavailable");
        }
      } finally {
        if (!cancelled) setHistoryLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [cityName, timeRange]);

  const latestObservedAqi =
    liveAqi ??
    (historyData.length ? historyData[historyData.length - 1]?.aqi : null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const h = await analyticsService.checkHealth();
        if (!cancelled) setBackendStatus(h?.status === "healthy" ? "online" : "offline");
      } catch {
        if (!cancelled) setBackendStatus("offline");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [cityName]);

  useEffect(() => {
    if (!cityName) return;
    let cancelled = false;
    (async () => {
      setXaiError(null);
      try {
        const xaiRes = await analyticsService.getFeatureImportance(cityName, latestObservedAqi);
        if (!cancelled) {
          setFeatureImportance(xaiRes.xai || []);
          setPollutantDrivers(xaiRes.pollutantDrivers || []);
          setXaiMethod(xaiRes.method || "XGBoost TreeSHAP");
        }
      } catch (err) {
        if (!cancelled) {
          setFeatureImportance([]);
          setPollutantDrivers([]);
          setXaiError(err?.response?.data?.detail || "XAI attributions unavailable");
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [cityName, latestObservedAqi]);

  const metricOptions = ["aqi", "pm25", "pm10", "no2", "o3"];
  const metricEmojis = { aqi: "📊", pm25: "💨", pm10: "🌫️", no2: "🟡", o3: "🌀" };
  const validPoints = historyData.filter((row) => row[selectedMetric] != null);

  return (
    <div className="w-full space-y-4">
      {/* Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 sm:flex-nowrap">
        <div className="flex p-0.5 bg-[#101525]/70 rounded-xl border border-[#384358]/20">
          {[
            { k: "trend", label: "📈 Trend" },
            { k: "xai", label: "🧠 XAI" },
          ].map((opt) => (
            <button
              key={opt.k}
              onClick={() => setActiveChart(opt.k)}
              className={`px-3 py-1.5 rounded-lg text-xs font-black uppercase tracking-wide transition-all
                ${activeChart === opt.k
                  ? "bg-[#B51A2B] text-[#101525] shadow-md"
                  : "text-[#9BA3AF] hover:text-[#FFA586]"}`}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {activeChart === "trend" && (
            <div className="flex gap-1">
              {metricOptions.map((m) => {
                const available = historyData.some((r) => r[m] != null);
                return (
                  <button
                    key={m}
                    disabled={!available && historyData.length > 0}
                    onClick={() => setSelectedMetric(m)}
                    className={`px-2 py-1 rounded-lg text-[10px] font-black transition-all border disabled:opacity-30
                      ${selectedMetric === m
                        ? "bg-[#B51A2B]/20 border-[#384358]/50 text-[#B51A2B]"
                        : "border-transparent text-[#9BA3AF] hover:text-[#FFA586]"}`}
                  >
                    {metricEmojis[m]} {m.toUpperCase()}
                  </button>
                );
              })}
            </div>
          )}
          <select
            value={timeRange}
            onChange={(e) => setTimeRange(Number(e.target.value))}
            aria-label="Select history window"
            className="bg-[#101525] border border-[#384358]/25 rounded-lg px-2 py-1 text-[9px] font-bold text-[#FFA586] outline-none"
          >
            <option value={7}>7D</option>
            <option value={14}>14D</option>
            <option value={30}>30D</option>
          </select>
        </div>
      </div>

      {/* Chart Area */}
      <div className="h-44 w-full min-h-[176px]">
        {activeChart === "trend" ? (
          historyLoading ? (
            <div className="h-full flex items-center justify-center text-xs text-[#9BA3AF] animate-pulse">
              Loading verified historical observations...
            </div>
          ) : historyError ? (
            <div className="h-full flex items-center justify-center text-xs text-orange-400 border border-dashed border-orange-500/20 rounded-2xl px-4 text-center">
              {historyError}
            </div>
          ) : validPoints.length === 0 ? (
            <div className="h-full flex items-center justify-center text-xs text-[#9BA3AF] border border-dashed border-[#384358]/20 rounded-2xl px-4 text-center">
              No verified {selectedMetric.toUpperCase()} observations available in this time window for {cityName}.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%" minHeight={176}>
              <AreaChart data={historyData} margin={{ top: 5, right: 5, left: -24, bottom: 0 }}>
                <defs>
                  <linearGradient id="aGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#B51A2B" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#B51A2B" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(56,67,88,0.1)" />
                <XAxis
                  dataKey="date"
                  tick={{ fill: "#9BA3AF", fontSize: 8, fontWeight: 800 }}
                  axisLine={false}
                  tickLine={false}
                  interval="preserveStartEnd"
                />
                <YAxis tick={{ fill: "#9BA3AF", fontSize: 8 }} axisLine={false} tickLine={false} />
                <Tooltip content={<AreaTooltip />} />
                <Area
                  type="monotone"
                  dataKey={selectedMetric}
                  connectNulls={false}
                  stroke="#B51A2B"
                  strokeWidth={2}
                  fill="url(#aGrad)"
                  dot={validPoints.length <= 5 ? { r: 3, fill: "#FFA586" } : false}
                  activeDot={{ r: 4, fill: "#B51A2B", stroke: "#FFA586", strokeWidth: 2 }}
                />
              </AreaChart>
            </ResponsiveContainer>
          )
        ) : xaiError ? (
          <div className="h-full flex items-center justify-center text-xs text-orange-400 border border-dashed border-orange-500/20 rounded-2xl px-4 text-center">
            {xaiError}
          </div>
        ) : featureImportance.length === 0 ? (
          <div className="h-full flex items-center justify-center text-xs text-[#9BA3AF] animate-pulse">
            Computing XGBoost TreeSHAP attributions...
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%" minHeight={176}>
            <BarChart
              layout="vertical"
              data={featureImportance.map((f) => ({ ...f, vis: f.score * 100 }))}
              margin={{ top: 0, right: 32, left: 4, bottom: 0 }}
            >
              <XAxis type="number" hide />
              <YAxis
                dataKey="feature"
                type="category"
                width={126}
                axisLine={false}
                tickLine={false}
                tick={{ fill: "#9BA3AF", fontSize: 9, fontWeight: 700 }}
              />
              <Tooltip content={<BarTooltip />} cursor={{ fill: "rgba(181,26,43,0.04)" }} />
              <Bar
                dataKey="vis"
                radius={[0, 4, 4, 0]}
                fill="#B51A2B"
                barSize={10}
                label={{ position: "right", fill: "#9BA3AF", fontSize: 8, formatter: (v) => `${v?.toFixed(1)}%` }}
              />
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* Measured Pollutant Drivers (XAI Tab) or Limited History Notice (Trend Tab) */}
      {activeChart === "trend" && historyNote && (
        <p className="text-[10px] text-[#9BA3AF] italic bg-[#101525]/50 px-3 py-1.5 rounded-lg border border-[#384358]/20">
          ℹ️ {historyNote}
        </p>
      )}

      {activeChart === "xai" && pollutantDrivers.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-[10px]">
          <span className="text-[#9BA3AF] font-black uppercase tracking-wider">Measured Pollutants:</span>
          {pollutantDrivers.slice(0, 4).map((p) => (
            <span
              key={p.feature}
              className="px-2 py-0.5 rounded-md bg-[#101525]/70 border border-[#384358]/30 text-[#FFA586] font-bold"
            >
              {p.feature}: {p.concentration} ({Math.round(p.score * 100)}%)
            </span>
          ))}
        </div>
      )}

      {/* Status bar */}
      <div className="flex justify-between items-center pt-3 border-t border-[#384358]/15">
        <div className="flex items-center gap-2 text-[9px] font-black uppercase">
          <div className={`w-1.5 h-1.5 rounded-full ${backendStatus === "online" ? "bg-[#B51A2B]" : "bg-red-400"}`} />
          <span className={backendStatus === "online" ? "text-[#B51A2B]" : "text-red-400"}>
            {backendStatus === "online" ? "✅ Analytics Active" : "⚠️ Degraded Mode"}
          </span>
        </div>
        <div className="text-[8px] font-black text-[#9BA3AF] uppercase tracking-widest">
          📡 WAQI · 🧠 {xaiMethod}
        </div>
      </div>
    </div>
  );
}
