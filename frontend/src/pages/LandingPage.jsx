// eslint-disable-next-line no-unused-vars
import { motion, useScroll, useTransform } from "framer-motion";
import { ArrowRight, Globe, ChevronDown, CheckCircle, Sparkles } from "lucide-react";
import { useNavigate } from "react-router-dom";
import PollutionHeatmap from "../Components/PollutionHeatmap";

/* ── FEATURES ── */
const FEATURES = [
  { emoji: "⏱️", label: "6-Hour AQI Forecast", desc: "ML ensemble trajectory (LSTM, XGBoost & SARIMA) anchored to live WAQI readings for the next 6 hours.", color: "#B51A2B", tag: "HERO FEATURE" },
  { emoji: "🧠", label: "Explainable AI (XAI)", desc: "XGBoost TreeSHAP feature attributions and measured pollutant shares explain what drives each forecast.", color: "#FFA586", tag: "AI POWERED" },
  { emoji: "🛡️", label: "Personalized Health Guard", desc: "Persona-aware preventive guidance for General Public, Children/Elderly, and Athletes aligned with US-EPA standards.", color: "#B51A2B", tag: "HEALTH AI" },
  { emoji: "🗺️", label: "Live Pollution Heatmap", desc: "Nationwide India AQI heatmap with 10x10 regional grid and real WAQI station markers across 45+ cities.", color: "#FFA586", tag: "LIVE DATA" },
  { emoji: "📊", label: "Historical Analytics", desc: "Verified historical pollutant and AQI trend visualizations with clear date axes and missing-data awareness.", color: "#384358", tag: "ANALYTICS" },
  { emoji: "📡", label: "Quota-Safe WAQI Sync", desc: "Deduplicated, cached live telemetry from the World Air Quality Index (WAQI) API.", color: "#B51A2B", tag: "LIVE" },
  { emoji: "🎯", label: "India Location Search", desc: "Fuzzy location matching and geocoding strictly bounded within India's geographical coordinates.", color: "#FFA586", tag: "INDIA" },
  { emoji: "⚡", label: "Groq AI Briefings", desc: "High-speed Groq LLM health briefings strictly grounded in live station observations with deterministic fallback.", color: "#384358", tag: "GROQ AI" },
];

const STATS = [
  { value: "45+", label: "Indian Cities Monitored", emoji: "🏙️" },
  { value: "10×10", label: "Regional Grid Coverage", emoji: "🗺️" },
  { value: "6 hr", label: "Ensemble Forecast Horizon", emoji: "🔮" },
  { value: "3", label: "Health Personas", emoji: "🛡️" },
];

function ScrollBar() {
  const { scrollYProgress } = useScroll();
  const width = useTransform(scrollYProgress, [0, 1], ["0%", "100%"]);
  return (
    <div className="fixed top-0 left-0 right-0 h-[2px] z-[999] bg-[#242F49]">
      <motion.div className="h-full bg-gradient-to-r from-[#B51A2B] via-[#FFA586] to-[#541A2B]" style={{ width }} />
    </div>
  );
}

const Reveal = ({ children, delay = 0, className = "" }) => (
  <motion.div
    initial={{ opacity: 0, y: 40 }}
    whileInView={{ opacity: 1, y: 0 }}
    viewport={{ once: true, margin: "-80px" }}
    transition={{ duration: 0.7, delay, ease: [0.22, 1, 0.36, 1] }}
    className={className}
  >
    {children}
  </motion.div>
);

function AuroraBackground() {
  return (
    <div className="absolute inset-0 overflow-hidden pointer-events-none z-0">
      <motion.div
        className="absolute rounded-full"
        style={{
          width: 900,
          height: 900,
          top: "-25%",
          left: "-20%",
          background: "conic-gradient(from 0deg at 40% 40%, #B51A2B22, #242F49 40%, #541A2B18, #101525 70%, #B51A2B22)",
          filter: "blur(90px)",
        }}
        animate={{ rotate: [0, 360] }}
        transition={{ duration: 28, repeat: Infinity, ease: "linear" }}
      />
      <motion.div
        className="absolute rounded-full"
        style={{
          width: 800,
          height: 800,
          bottom: "-25%",
          right: "-15%",
          background: "conic-gradient(from 180deg at 60% 60%, #FFA58615, #242F49 30%, #541A2B20, #101525 65%, #FFA58615)",
          filter: "blur(100px)",
        }}
        animate={{ rotate: [360, 0] }}
        transition={{ duration: 22, repeat: Infinity, ease: "linear" }}
      />
      <motion.div
        className="absolute rounded-full"
        style={{
          width: 500,
          height: 500,
          top: "30%",
          left: "50%",
          background: "radial-gradient(circle, #B51A2B12 0%, transparent 70%)",
          filter: "blur(60px)",
          translateX: "-50%",
        }}
        animate={{ scale: [1, 1.3, 1], opacity: [0.6, 1, 0.6] }}
        transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
      />
      <div
        className="absolute inset-0 opacity-[0.35]"
        style={{
          backgroundImage: "radial-gradient(circle, #FFA58630 1px, transparent 1px)",
          backgroundSize: "36px 36px",
          maskImage: "radial-gradient(ellipse 80% 70% at 50% 50%, black, transparent)",
          WebkitMaskImage: "radial-gradient(ellipse 80% 70% at 50% 50%, black, transparent)",
        }}
      />
      {[...Array(16)].map((_, i) => (
        <motion.div
          key={i}
          className="absolute rounded-full"
          style={{
            width: `${1.5 + (i % 3) * 1.5}px`,
            height: `${1.5 + (i % 3) * 1.5}px`,
            left: `${(i * 5.8 + 4) % 95}%`,
            top: `${(i * 6.7 + 5) % 90}%`,
            background: i % 4 === 0 ? "#B51A2B" : i % 4 === 1 ? "#FFA586" : i % 4 === 2 ? "#541A2B" : "#384358",
            boxShadow: `0 0 ${4 + (i % 4)}px currentColor`,
          }}
          animate={{ y: [-10, 10, -10], opacity: [0.2, 0.9, 0.2] }}
          transition={{ duration: 3 + (i % 5), repeat: Infinity, delay: i * 0.22, ease: "easeInOut" }}
        />
      ))}
    </div>
  );
}

export default function LandingPage() {
  const navigate = useNavigate();

  return (
    <div className="bg-[#101525] min-h-screen text-[#FFA586] overflow-x-hidden">
      <ScrollBar />

      {/* NAV */}
      <nav className="fixed top-4 left-1/2 -translate-x-1/2 z-50 w-[95%] max-w-6xl h-14 sm:h-16 rounded-2xl bg-[#101525]/80 backdrop-blur-2xl border border-[#384358]/20 flex items-center justify-between px-4 sm:px-8 shadow-2xl transition-all duration-300">
        <div className="flex items-center gap-2 sm:gap-3 group cursor-pointer" onClick={() => navigate("/")}>
          <div className="w-7 h-7 sm:w-8 sm:h-8 rounded-lg bg-gradient-to-br from-[#B51A2B] to-[#FFA586] flex items-center justify-center shadow-lg shadow-[#B51A2B]/20">
            <span className="text-xs sm:text-sm">🌍</span>
          </div>
          <span className="font-black text-base sm:text-lg text-[#FFA586] tracking-tighter">
            AeroGuard<span className="text-[#B51A2B] animate-pulse">.ai</span>
          </span>
        </div>

        <div className="hidden md:flex items-center gap-10 text-[10px] uppercase font-black tracking-widest text-[#9BA3AF]">
          <a href="#features" className="inline-flex items-center justify-center leading-none hover:text-[#FFA586] transition-all hover:scale-110">Capabilities</a>
          <a href="#heatmap" className="inline-flex items-center justify-center leading-none hover:text-[#FFA586] transition-all hover:scale-110">Live Map</a>
          <a href="#about" className="inline-flex items-center justify-center leading-none hover:text-[#FFA586] transition-all hover:scale-110">Project</a>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => navigate("/dashboard")}
            className="px-3 sm:px-6 py-2 sm:py-2.5 rounded-xl bg-[#B51A2B] text-white text-[9px] sm:text-[10px] font-black uppercase tracking-widest hover:bg-[#B51A2B]/80 transition-all shadow-lg shadow-[#B51A2B]/20 flex items-center gap-1.5 sm:gap-2 active:scale-95"
          >
            <span>Launch</span>
            <span className="hidden sm:inline">Console</span>
            <ArrowRight size={11} />
          </button>
        </div>
      </nav>

      {/* HERO */}
      <section className="relative min-h-screen flex flex-col items-center justify-center text-center px-6 pt-20 pb-16 overflow-hidden">
        <AuroraBackground />

        <div className="relative z-10 max-w-5xl mx-auto space-y-6 sm:space-y-8">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6 }}
            className="inline-flex items-center gap-2 px-3 sm:px-5 py-1.5 sm:py-2 rounded-full bg-[#242F49]/80 border border-[#384358]/50 backdrop-blur-xl"
          >
            <span>✨</span>
            <span className="text-[9px] sm:text-[10px] font-black text-[#B51A2B] tracking-widest uppercase flex items-center gap-2">
              <span className="cursive-accent normal-case tracking-normal text-[#FFA586] mr-1">AI-Powered</span>
              <span className="hidden sm:inline">Atmospheric Intelligence</span>
              <span className="sm:hidden">Air AI</span>
            </span>
            <span>✨</span>
          </motion.div>

          <motion.div initial={{ opacity: 0, y: 40 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.9, delay: 0.15 }}>
            <h1 className="text-4xl sm:text-6xl md:text-7xl lg:text-8xl font-black tracking-tighter leading-[0.9] font-display">
              <span className="text-[#FFA586] block text-glow">Invisible Threats,</span>
              <span className="block mt-2 text-gradient py-2">Visible Solutions. 💨</span>
            </h1>
          </motion.div>

          <motion.p
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.5, duration: 0.8 }}
            className="text-base sm:text-lg md:text-xl text-[#FFA586] max-w-2xl mx-auto font-medium leading-relaxed italic px-2 sm:px-0"
          >
            Hyper-local air quality intelligence designed for your health.
            <br className="hidden md:block" />
            <span className="text-[#D1A5A5] not-italic text-sm font-bold tracking-wide mt-2 block">
              <span className="cursive-accent text-lg">Real-time</span> · 🤖 AI Forecast · <span className="cursive-accent text-lg">Personalised</span>
            </span>
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.7 }}
            className="flex flex-col sm:flex-row items-center justify-center gap-3 sm:gap-4"
          >
            <motion.button
              onClick={() => navigate("/dashboard")}
              whileHover={{ scale: 1.04, boxShadow: "0 20px 60px rgba(181,26,43,0.45)" }}
              whileTap={{ scale: 0.97 }}
              className="w-full sm:w-auto flex items-center justify-center gap-3 px-8 py-4 rounded-2xl bg-[#B51A2B] text-[#101525] font-black text-sm shadow-xl shadow-[#B51A2B]/30"
            >
              🚀 Launch Dashboard <ArrowRight size={16} />
            </motion.button>
            <motion.a
              href="#features"
              whileHover={{ scale: 1.04 }}
              whileTap={{ scale: 0.97 }}
              className="w-full sm:w-auto flex items-center justify-center gap-3 px-8 py-4 rounded-2xl bg-[#242F49] border border-[#384358]/40 text-[#FFA586] font-black text-sm cursor-pointer hover:border-[#B51A2B]/50 transition-all"
            >
              🔍 Explore Features
            </motion.a>
          </motion.div>

          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 1 }}
            className="flex flex-wrap items-center justify-center gap-2"
          >
            {["🇮🇳 India Coverage", "⏱️ 6h Forecast", "🧠 Explainable AI", "📊 Live Analytics", "🛡️ Health Guards"].map((t) => (
              <span
                key={t}
                className="px-3 py-1 rounded-full text-[10px] font-black uppercase tracking-wider border border-[#384358]/30 bg-[#242F49]/60 text-[#D1A5A5]"
              >
                {t}
              </span>
            ))}
          </motion.div>
        </div>

        <motion.a
          href="#features"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1.4 }}
          className="absolute bottom-8 left-1/2 -translate-x-1/2 flex flex-col items-center gap-1 text-[#9BA3AF] cursor-pointer"
        >
          <span className="text-[9px] font-black uppercase tracking-widest">Scroll to explore</span>
          <motion.div animate={{ y: [0, 6, 0] }} transition={{ duration: 1.4, repeat: Infinity }}>
            <ChevronDown size={18} />
          </motion.div>
        </motion.a>
      </section>

      {/* STATS */}
      <section className="py-6 border-y border-[#384358]/15 bg-[#242F49]/30 backdrop-blur-sm">
        <div className="max-w-5xl mx-auto grid grid-cols-2 sm:grid-cols-4 gap-4 px-8">
          {STATS.map((s, i) => (
            <Reveal key={s.label} delay={i * 0.1}>
              <div className="text-center space-y-1">
                <div className="text-2xl">{s.emoji}</div>
                <div className="text-2xl font-black text-[#FFA586]">{s.value}</div>
                <div className="text-[10px] font-bold text-[#9BA3AF] uppercase tracking-widest">{s.label}</div>
              </div>
            </Reveal>
          ))}
        </div>
      </section>

      {/* FEATURES */}
      <section id="features" className="py-24 px-6 sm:px-12 relative overflow-hidden">
        <div className="max-w-6xl mx-auto">
          <Reveal className="text-center mb-16 space-y-4">
            <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-[#242F49] border border-[#384358]/30">
              <Sparkles size={12} className="text-[#B51A2B]" />
              <span className="text-[10px] font-black uppercase tracking-widest text-[#B51A2B]">Platform Capabilities</span>
            </div>
            <h2 className="text-4xl md:text-5xl font-black text-[#FFA586] tracking-tight font-display text-glow">
              Everything you need to<br />
              <span className="text-gradient py-1">breathe with confidence</span>
            </h2>
            <p className="text-[#9BA3AF] max-w-lg mx-auto text-sm leading-relaxed">
              From live sensor observations to TreeSHAP explainability and Groq-powered health briefings.
            </p>
          </Reveal>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {FEATURES.map((f, i) => (
              <Reveal key={f.label} delay={i * 0.06}>
                <motion.div
                  whileHover={{ y: -6, boxShadow: `0 20px 40px ${f.color}20` }}
                  className="glass-card rounded-2xl p-4 hover:border-[#B51A2B]/40 hover:-translate-y-1 transition-all duration-300 group cursor-default relative overflow-hidden h-full flex flex-col gap-4"
                >
                  <div className="flex justify-between items-start">
                    <span className="text-3xl">{f.emoji}</span>
                    <span
                      className="text-[8px] font-black px-2 py-1 rounded-full border"
                      style={{ color: f.color, borderColor: `${f.color}40`, background: `${f.color}12` }}
                    >
                      {f.tag}
                    </span>
                  </div>
                  <div>
                    <h3 className="card-title text-sm mb-2 text-interactive">{f.label}</h3>
                    <p className="text-xs text-[#9BA3AF] leading-relaxed font-medium">{f.desc}</p>
                  </div>
                </motion.div>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* LIVE HEATMAP */}
      <section id="heatmap" className="py-20 px-6 sm:px-12 border-t border-[#384358]/10">
        <Reveal className="text-center mb-10 space-y-3">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-[#242F49] border border-[#384358]/30">
            <Globe size={12} className="text-[#B51A2B]" />
            <span className="text-[10px] font-black uppercase tracking-widest text-[#B51A2B]">Live Heatmap</span>
            <div className="w-1.5 h-1.5 rounded-full bg-[#B51A2B] animate-pulse ml-1" />
          </div>
          <h2 className="text-4xl font-black text-[#FFA586] font-display text-glow">
            Real-time pollution <span className="cursive-accent text-3xl">across India</span> 🗺️
          </h2>
          <p className="text-sm text-[#9BA3AF] max-w-lg mx-auto">
            Live WAQI station readings across India on a 10×10 regional grid. Search any Indian city to inspect local conditions.
          </p>
        </Reveal>
        <Reveal delay={0.2}>
          <div className="max-w-6xl mx-auto rounded-3xl overflow-hidden border border-[#384358]/30 shadow-2xl h-[540px] sm:h-[640px]">
            <PollutionHeatmap />
          </div>
        </Reveal>
      </section>

      {/* ABOUT */}
      <section id="about" className="py-24 px-6 sm:px-12 border-t border-[#384358]/10 relative overflow-hidden">
        <div className="max-w-5xl mx-auto relative z-10">
          <Reveal className="text-center mb-16 space-y-4">
            <h2 className="text-4xl md:text-5xl font-black text-[#FFA586] leading-tight font-display">
              What is <span className="text-gradient">AeroGuard.ai</span>?
            </h2>
          </Reveal>

          <Reveal delay={0.1} className="mb-12">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 max-w-3xl mx-auto">
              {[
                "6-hour AI forecast combining LSTM, XGBoost & SARIMA",
                "Explainable AI (XGBoost TreeSHAP) showing real model drivers",
                "Persona-aware preventive health guidance (US-EPA)",
                "India-bounded heatmap across 45+ cities & 10x10 regional grid",
                "Quota-safe cached WAQI station streams & server tile proxy",
                "Groq-powered grounded briefings with deterministic fallback",
              ].map((text) => (
                <div
                  key={text}
                  className="flex items-start gap-3 p-4 rounded-2xl bg-[#101525]/60 border border-[#384358]/15"
                >
                  <CheckCircle size={14} className="text-[#B51A2B] mt-0.5 flex-shrink-0" />
                  <span className="text-xs text-[#FFA586] font-medium leading-relaxed">{text}</span>
                </div>
              ))}
            </div>
          </Reveal>

          <Reveal delay={0.15} className="text-center space-y-4 max-w-2xl mx-auto pt-6 border-t border-[#384358]/15">
            <p className="text-sm text-[#9BA3AF] leading-relaxed">
              Built at the <strong className="text-[#FFA586]">AIColegion Hackathon 2026</strong> at VESIT.
            </p>
            <motion.button
              onClick={() => navigate("/dashboard")}
              whileHover={{ scale: 1.04 }}
              whileTap={{ scale: 0.97 }}
              className="inline-flex items-center gap-3 px-6 py-3 rounded-2xl bg-[#B51A2B] text-[#101525] font-black text-sm shadow-lg shadow-[#B51A2B]/25"
            >
              🚀 Try AeroGuard <ArrowRight size={14} />
            </motion.button>
          </Reveal>
        </div>
      </section>

      <footer className="py-6 sm:py-8 px-5 sm:px-8 border-t border-[#384358]/15 flex flex-col sm:flex-row flex-wrap justify-between items-center gap-3 bg-[#101525]/80">
        <div className="flex items-center gap-2">
          <span className="text-lg">🌍</span>
          <span className="text-xs font-black text-[#FFA586]">
            AeroGuard<span className="text-[#B51A2B]">.ai</span>
          </span>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-3 sm:gap-6 text-[10px] font-bold text-[#9BA3AF] uppercase tracking-widest">
          <span>🏆 AIColegion 2026 · VESIT</span>
          <span>© 2026</span>
        </div>
        <div className="flex items-center gap-1.5">
          <div className="w-1.5 h-1.5 rounded-full bg-[#B51A2B] animate-pulse" />
          <span className="text-[10px] font-black text-[#B51A2B] uppercase tracking-widest">All Systems Live</span>
        </div>
      </footer>
    </div>
  );
}
