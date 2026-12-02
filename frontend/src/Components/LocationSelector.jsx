import { Search, MapPin, Loader2, X } from "lucide-react";
import { API_BASE_URL } from "../api/apiConfig";
import { useState, useRef, useEffect } from "react";

export default function LocationSearch({ onSelect }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [focused, setFocused] = useState(false);
  const ref = useRef(null);
  const debounceRef = useRef(null);

  const performSearch = async (text) => {
    const cleaned = text.trim();
    if (cleaned.length < 2) {
      setResults([]);
      setError(null);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/v1/realtime-aqi/search?q=${encodeURIComponent(cleaned)}`
      );
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const payload = await res.json();
      const rawItems = Array.isArray(payload) ? payload : payload.results || [];
      setResults(
        rawItems
          .filter((it) => it && it.lat != null && it.lon != null)
          .map((it) => ({
            displayName: it.display_name || it.name,
            name: it.name || (it.display_name ? it.display_name.split(",")[0].trim() : cleaned),
            lat: parseFloat(it.lat),
            lon: parseFloat(it.lon),
          }))
      );
    } catch {
      setResults([]);
      setError("Search service temporarily unavailable");
    } finally {
      setLoading(false);
    }
  };

  const handleChange = (text) => {
    setQuery(text);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    if (text.trim().length < 2) {
      setResults([]);
      setError(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    debounceRef.current = setTimeout(() => {
      performSearch(text);
    }, 250);
  };

  useEffect(() => {
    const handler = (e) => {
      if (ref.current && !ref.current.contains(e.target)) setFocused(false);
    };
    document.addEventListener("mousedown", handler);
    return () => {
      document.removeEventListener("mousedown", handler);
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, []);

  const showDropdown = focused && query.trim().length >= 2 && (results.length > 0 || error || !loading);

  return (
    <div ref={ref} className="relative w-full">
      <div
        className={`flex items-center gap-2.5 px-4 py-2.5 rounded-xl border transition-all duration-200
        ${focused
            ? "bg-[#242F49] border-[#384358]/60 shadow-[0_0_20px_rgba(181,26,43,0.08)]"
            : "bg-[#242F49]/70 border-[#384358]/25 hover:border-[#384358]/50"}`}
      >
        {loading ? (
          <Loader2 size={14} className="text-[#B51A2B] animate-spin shrink-0" />
        ) : (
          <Search
            size={14}
            className={`${focused ? "text-[#B51A2B]" : "text-[#9BA3AF]"} shrink-0 transition-colors`}
          />
        )}
        <input
          value={query}
          onFocus={() => setFocused(true)}
          onChange={(e) => handleChange(e.target.value)}
          placeholder="Search Indian cities (e.g. Delhi, Mumbai)…"
          aria-label="Search Indian locations"
          className="bg-transparent border-none outline-none w-full text-xs font-bold text-[#FFA586] placeholder:text-[#9BA3AF]/60 placeholder:font-medium"
        />
        {query && (
          <button
            type="button"
            onClick={() => {
              setQuery("");
              setResults([]);
              setError(null);
            }}
            aria-label="Clear search"
            className="text-[#9BA3AF] hover:text-[#FFA586] transition-colors shrink-0 min-h-0 p-0.5"
          >
            <X size={12} />
          </button>
        )}
      </div>

      {showDropdown && (
        <div className="absolute top-full left-0 right-0 mt-2 p-2 glass-card rounded-2xl border-[#384358]/30 shadow-2xl z-[200]">
          <div className="px-2 py-1.5 border-b border-[#384358]/15 mb-1 flex justify-between items-center">
            <span className="text-[9px] font-black uppercase tracking-widest text-[#9BA3AF]">
              India Search Results
            </span>
          </div>
          {error ? (
            <p className="px-3 py-2 text-[11px] text-orange-400 font-medium">{error}</p>
          ) : results.length === 0 ? (
            <p className="px-3 py-2 text-[11px] text-[#9BA3AF] font-medium">
              No matching Indian cities found for &ldquo;{query.trim()}&rdquo;.
            </p>
          ) : (
            <div className="space-y-0.5 max-h-52 overflow-y-auto">
              {results.map((loc, i) => (
                <button
                  key={`${loc.name}-${loc.lat}-${i}`}
                  onClick={() => {
                    onSelect(loc);
                    setQuery("");
                    setResults([]);
                    setFocused(false);
                  }}
                  className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl hover:bg-[#242F49] transition-all group"
                >
                  <div className="p-1.5 rounded-lg bg-[#101525]/60 group-hover:bg-[#B51A2B]/10 transition-colors">
                    <MapPin size={12} className="text-[#9BA3AF] group-hover:text-[#B51A2B]" />
                  </div>
                  <div className="flex flex-col items-start overflow-hidden text-left">
                    <span className="text-xs font-bold text-[#FFA586] group-hover:text-[#B51A2B] transition-colors truncate w-full">
                      {loc.name}
                    </span>
                    <span className="text-[10px] text-[#9BA3AF] truncate w-full">{loc.displayName}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
