import React, { useState, useEffect } from "react";
import { analyticsService } from "../api/analyticsService";

const SEV_CONFIG = {
  alert: { emoji: "🚨", color: "text-red-500", bg: "bg-red-500/10", border: "border-red-500/20", label: "Alert" },
  warning: { emoji: "⚠️", color: "text-orange-400", bg: "bg-orange-500/10", border: "border-orange-500/20", label: "Warning" },
  info: { emoji: "✅", color: "text-[#B51A2B]", bg: "bg-[#B51A2B]/10", border: "border-[#384358]/30", label: "Clear" },
};

const PERSONA_MAP = {
  general: "General Public",
  vulnerable: "Children / Elderly",
  outdoor: "Outdoor Workers / Athletes",
};

export default function AeroIntelligenceBriefing({ city = "Mumbai", persona = "general" }) {
  const [loading, setLoading] = useState(true);
  const [briefing, setBriefing] = useState(null);
  const [cooldown, setCooldown] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        setLoading(true);
        setCooldown(false);
        setError(null);
        const mappedPersona = PERSONA_MAP[persona] || persona || "General Public";
        const res = await analyticsService.getAIBriefing(city, mappedPersona);
        const norm = res?.data?.explanation ? res.data : res;
        if (!cancelled) setBriefing(norm);
      } catch (err) {
        if (!cancelled) {
          if (err.message === "RATE_LIMITED") {
            setCooldown(true);
          } else {
            setError(err.message || "AI briefing unavailable");
            setBriefing(null);
          }
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [city, persona]);

  if (loading) {
    return (
      <div className="space-y-3 animate-pulse">
        <div className="h-3 w-3/4 bg-[#242F49] rounded-full" />
        <div className="h-3 w-full bg-[#242F49] rounded-full" />
        <div className="h-3 w-2/3 bg-[#242F49] rounded-full" />
        <div className="h-3 w-1/2 bg-[#242F49] rounded-full opacity-50" />
      </div>
    );
  }

  if (cooldown) {
    return (
      <div className="py-6 text-center border border-dashed border-orange-500/20 rounded-2xl bg-orange-500/5">
        <p className="text-xl mb-2">⏳</p>
        <span className="text-[10px] font-bold text-orange-400 italic">AI rate limit reached. Cooldown active...</span>
      </div>
    );
  }

  if (error || !briefing) {
    return (
      <div className="py-6 text-center border border-dashed border-[#384358]/20 rounded-2xl px-4">
        <p className="text-xl mb-2">🛰️</p>
        <span className="text-[10px] font-bold text-[#9BA3AF] italic">
          {error || "Unable to retrieve live briefing."}
        </span>
      </div>
    );
  }

  const explanation = briefing.explanation || briefing.briefing;
  const sev = briefing.health_advisory?.severity || "info";
  const actions = briefing.health_advisory?.recommended_actions || [];
  const cfg = SEV_CONFIG[sev] || SEV_CONFIG.info;
  const modelLabel =
    briefing.provider === "groq"
      ? `Groq · ${briefing.model}`
      : "Deterministic Grounded Fallback";

  return (
    <div className="flex flex-col gap-4 h-full">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className={`flex items-center gap-2 self-start px-3 py-1.5 rounded-full border text-xs font-black uppercase ${cfg.border} ${cfg.bg} ${cfg.color}`}>
          <span>{cfg.emoji}</span>
          <span>
            {cfg.label} <span className="cursive-accent normal-case tracking-normal text-sm ml-0.5">Advisory</span>
          </span>
        </div>
        {briefing.aqi != null && (
          <span className="text-[10px] font-black uppercase text-[#9BA3AF]">
            Grounded AQI: <span className="text-[#FFA586]">{briefing.aqi}</span>
          </span>
        )}
      </div>

      <p className="text-xs font-bold text-[#FFA586] leading-relaxed flex-1 italic">{explanation}</p>

      {actions.length > 0 && (
        <div className="space-y-2">
          {actions.slice(0, 3).map((a, i) => (
            <div key={i} className="flex items-start gap-2 p-2.5 rounded-xl bg-[#101525]/60 border border-[#384358]/15">
              <span className="text-sm mt-0.5">{i === 0 ? "🎯" : i === 1 ? "💡" : "🔔"}</span>
              <p className="text-xs font-bold text-[#FFA586] leading-relaxed">{a}</p>
            </div>
          ))}
        </div>
      )}

      <div className="flex items-center justify-between pt-3 border-t border-[#384358]/15 mt-auto gap-2">
        <div className="flex items-center gap-1.5 min-w-0">
          <div className="w-1.5 h-1.5 rounded-full bg-[#B51A2B] animate-pulse shrink-0" />
          <span className="text-[9px] font-black uppercase text-[#9BA3AF] tracking-wider truncate">
            🧠 {modelLabel}
          </span>
        </div>
        <span className="text-[8px] font-black text-[#9BA3AF] opacity-60 shrink-0">Preventive Info Only</span>
      </div>
    </div>
  );
}
