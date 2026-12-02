import asyncio
import difflib
import logging
import math
import time
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from app.core.config import settings
from app.services.ml_service import MLServiceClient

logger = logging.getLogger(__name__)

# India geographical bounding box (mainland + islands)
INDIA_LAT_MIN = 6.5
INDIA_LAT_MAX = 37.5
INDIA_LON_MIN = 68.1
INDIA_LON_MAX = 97.4

IST_TZ = timezone(timedelta(hours=5, minutes=30))

# 45+ major Indian cities for nationwide monitoring & local fuzzy search
INDIAN_CITIES: Dict[str, Tuple[float, float]] = {
    "Delhi": (28.6139, 77.2090),
    "Mumbai": (19.0760, 72.8777),
    "Bangalore": (12.9716, 77.5946),
    "Bengaluru": (12.9716, 77.5946),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Kolkata": (22.5726, 88.3639),
    "Pune": (18.5204, 73.8567),
    "Ahmedabad": (23.0225, 72.5714),
    "Jaipur": (26.9124, 75.7873),
    "Lucknow": (26.8467, 80.9462),
    "Chandigarh": (30.7333, 76.7794),
    "Indore": (22.7196, 75.8577),
    "Surat": (21.1702, 72.8311),
    "Visakhapatnam": (17.6868, 83.2185),
    "Nagpur": (21.1458, 79.0882),
    "Patna": (25.5941, 85.1376),
    "Bhopal": (23.2599, 77.4126),
    "Ludhiana": (30.9010, 75.8573),
    "Agra": (27.1767, 78.0081),
    "Nashik": (19.9975, 73.7898),
    "Vadodara": (22.3072, 73.1812),
    "Faridabad": (28.4089, 77.3178),
    "Thane": (19.2183, 72.9781),
    "Meerut": (28.9845, 77.7064),
    "Rajkot": (22.3039, 70.8022),
    "Varanasi": (25.3176, 82.9739),
    "Srinagar": (34.0837, 74.7973),
    "Aurangabad": (19.8762, 75.3433),
    "Dhanbad": (23.7957, 86.4304),
    "Amritsar": (31.6340, 74.8723),
    "Ranchi": (23.3441, 85.3096),
    "Howrah": (22.5958, 88.2636),
    "Coimbatore": (11.0168, 76.9558),
    "Jabalpur": (23.1815, 79.9864),
    "Gwalior": (26.2183, 78.1828),
    "Vijayawada": (16.5062, 80.6480),
    "Madurai": (9.9252, 78.1198),
    "Guwahati": (26.1445, 91.7362),
    "Shimla": (31.1048, 77.1734),
    "Dehradun": (30.3165, 78.0322),
    "Panaji": (15.4909, 73.8278),
    "Shillong": (25.5788, 91.8933),
    "Raipur": (21.2514, 81.6296),
    "Bhubaneswar": (20.2961, 85.8245),
    "Kanpur": (26.4499, 80.3319),
    "Kochi": (9.9312, 76.2673),
    "Thiruvananthapuram": (8.5241, 76.9366),
    "Noida": (28.5355, 77.3910),
    "Gurgaon": (28.4595, 77.0266),
    "Ghaziabad": (28.6692, 77.4538),
    "Mysore": (12.2958, 76.6394),
    "Jodhpur": (26.2389, 73.0243),
    "Kota": (25.2138, 75.8648),
    "Prayagraj": (25.4358, 81.8463),
    "Jamshedpur": (22.8046, 86.2029),
}

# Common spelling / alias normalization for Indian cities
CITY_ALIASES: Dict[str, str] = {
    "bombay": "Mumbai",
    "mumbay": "Mumbai",
    "new delhi": "Delhi",
    "dilli": "Delhi",
    "bengaluru": "Bangalore",
    "banglore": "Bangalore",
    "madras": "Chennai",
    "calcutta": "Kolkata",
    "gurugram": "Gurgaon",
    "allahabad": "Prayagraj",
    "trivandrum": "Thiruvananthapuram",
    "cochin": "Kochi",
    "mysuru": "Mysore",
    "vizag": "Visakhapatnam",
    "banaras": "Varanasi",
    "benares": "Varanasi",
}

POPULAR_INDIAN_CITIES: List[str] = [
    city for city in INDIAN_CITIES.keys() if city != "Bengaluru"
][:45]

# Caches and singleflight locks
_CACHE: Dict[str, Tuple[float, Any]] = {}
_CACHE_LOCKS: Dict[str, asyncio.Lock] = {}
_TILE_CACHE: Dict[str, Tuple[float, bytes]] = {}
_OBSERVATION_LOG: Dict[str, List[Dict[str, Any]]] = {}

TRANSPARENT_1PX_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\x0d\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def is_within_india(lat: Optional[float], lon: Optional[float]) -> bool:
    """Validate whether coordinates fall within India's geographical bounds."""
    if lat is None or lon is None:
        return False
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return False
    if not (math.isfinite(lat_f) and math.isfinite(lon_f)):
        return False
    return INDIA_LAT_MIN <= lat_f <= INDIA_LAT_MAX and INDIA_LON_MIN <= lon_f <= INDIA_LON_MAX


def get_aqi_category(aqi: Optional[float]) -> str:
    """Classify numeric US-EPA AQI value into standard risk categories."""
    if aqi is None:
        return "Unknown"
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Moderate"
    if aqi <= 150:
        return "Unhealthy for Sensitive Groups"
    if aqi <= 200:
        return "Unhealthy"
    if aqi <= 300:
        return "Very Unhealthy"
    return "Hazardous"


def _safe_float(val: Any) -> Optional[float]:
    if val is None or val == "-" or isinstance(val, bool):
        return None
    try:
        num = float(val)
        return num if math.isfinite(num) else None
    except (TypeError, ValueError):
        return None


def _safe_int(val: Any) -> Optional[int]:
    num = _safe_float(val)
    return int(round(num)) if num is not None else None


def _get_lock(key: str) -> asyncio.Lock:
    lock = _CACHE_LOCKS.get(key)
    if lock is None:
        lock = asyncio.Lock()
        _CACHE_LOCKS[key] = lock
    return lock


def _get_cached(key: str) -> Optional[Any]:
    entry = _CACHE.get(key)
    if not entry:
        return None
    expires_at, data = entry
    if time.monotonic() < expires_at:
        return data
    _CACHE.pop(key, None)
    return None


def _set_cached(key: str, data: Any, ttl_seconds: int) -> None:
    if len(_CACHE) > 512:
        now = time.monotonic()
        expired = [k for k, (exp, _) in _CACHE.items() if exp <= now]
        for k in expired:
            _CACHE.pop(k, None)
        if len(_CACHE) > 512:
            oldest_key = next(iter(_CACHE))
            _CACHE.pop(oldest_key, None)
    _CACHE[key] = (time.monotonic() + ttl_seconds, data)


def clear_waqi_cache() -> None:
    """Clear in-memory WAQI and tile caches (useful for tests)."""
    _CACHE.clear()
    _TILE_CACHE.clear()


def normalize_city_query(city: str) -> str:
    """Normalize and sanitize city query while handling common Indian aliases."""
    cleaned = " ".join(city.strip().split())
    if not cleaned:
        return ""
    alias = CITY_ALIASES.get(cleaned.lower())
    if alias:
        return alias
    return cleaned


def _record_observation(city_key: str, normalized: Dict[str, Any]) -> None:
    """Store verified live reading in bounded in-memory history log."""
    key = city_key.lower()
    entries = _OBSERVATION_LOG.setdefault(key, [])
    today_str = datetime.now(IST_TZ).strftime("%Y-%m-%d")
    pollutants = normalized.get("pollutants", {})
    record = {
        "date": today_str,
        "timestamp": normalized.get("timestamp"),
        "aqi": normalized.get("aqi"),
        "pm25": pollutants.get("pm25"),
        "pm10": pollutants.get("pm10"),
        "no2": pollutants.get("no2"),
        "o3": pollutants.get("o3"),
        "so2": pollutants.get("so2"),
        "co": pollutants.get("co"),
        "source": "waqi_live",
    }
    if entries and entries[-1]["date"] == today_str:
        entries[-1] = record
    else:
        entries.append(record)
        if len(entries) > 60:
            entries.pop(0)


def _normalize_waqi_payload(raw_data: Dict[str, Any], requested_city: Optional[str] = None) -> Dict[str, Any]:
    """
    Normalize raw WAQI payload into a consistent structure compatible with
    both the legacy WAQI schemas and all AeroGuard frontend components.
    Missing pollutant readings remain None rather than being converted to zero.
    """
    aqi_int = _safe_int(raw_data.get("aqi"))
    if aqi_int is None or aqi_int < 0:
        raise HTTPException(
            status_code=404,
            detail="Monitoring station currently reports no valid AQI measurement.",
        )

    city_obj = raw_data.get("city") or {}
    station_name = city_obj.get("name") or requested_city or "Unknown Station"
    geo = city_obj.get("geo") or []
    lat = _safe_float(geo[0]) if len(geo) >= 1 else None
    lon = _safe_float(geo[1]) if len(geo) >= 2 else None

    iaqi = raw_data.get("iaqi") or {}
    pollutants = {
        key: _safe_float((iaqi.get(key) or {}).get("v"))
        for key in ("pm25", "pm10", "no2", "o3", "so2", "co")
    }

    temperature = _safe_float((iaqi.get("t") or {}).get("v"))
    humidity = _safe_float((iaqi.get("h") or {}).get("v"))
    wind_speed = _safe_float((iaqi.get("w") or {}).get("v"))
    pressure = _safe_float((iaqi.get("p") or {}).get("v"))

    dominant = raw_data.get("dominentpol")
    if not dominant or dominant == "-":
        measured = {k: v for k, v in pollutants.items() if v is not None}
        dominant = max(measured, key=measured.get) if measured else "pm25"

    timestamp = (raw_data.get("time") or {}).get("iso") or datetime.now(IST_TZ).isoformat()
    category = get_aqi_category(aqi_int)

    # Extract causal-only (day <= today) and full forecast nodes cleanly
    forecast_node = raw_data.get("forecast") or {}

    normalized = {
        "aqi": aqi_int,
        "idx": raw_data.get("idx"),
        "station": station_name,
        "city": {
            "name": station_name,
            "geo": [lat, lon] if lat is not None and lon is not None else [],
            "url": city_obj.get("url") or "",
        },
        "lat": lat,
        "lon": lon,
        "category": category,
        "dominentpol": dominant,
        "dominant_pollutant": dominant,
        "timestamp": timestamp,
        "iaqi": iaqi,
        "pollutants": pollutants,
        # Top-level pollutant & weather convenience keys expected by frontend widgets
        "pm25": pollutants["pm25"],
        "pm10": pollutants["pm10"],
        "no2": pollutants["no2"],
        "o3": pollutants["o3"],
        "so2": pollutants["so2"],
        "co": pollutants["co"],
        "temperature": temperature,
        "humidity": humidity,
        "wind_speed": wind_speed,
        "pressure": pressure,
        "forecast": forecast_node,
        "attributions": raw_data.get("attributions") or [],
        "source": "waqi",
    }

    obs_key = requested_city or station_name
    if obs_key:
        _record_observation(obs_key, normalized)

    return normalized


async def _waqi_get_json(url: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Execute WAQI HTTP GET with bounded retries, timeouts, and safe error logging."""
    max_retries = max(0, settings.WAQI_MAX_RETRIES)
    timeout = settings.WAQI_TIMEOUT_SECONDS
    last_exc: Optional[Exception] = None

    async with httpx.AsyncClient(timeout=timeout) as client:
        for attempt in range(max_retries + 1):
            try:
                response = await client.get(url, params=params)
                if response.status_code in (429, 502, 503, 504) and attempt < max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
                if response.status_code == 429:
                    raise HTTPException(
                        status_code=429,
                        detail="WAQI API rate limit reached. Please retry shortly.",
                    )
                response.raise_for_status()
                return response.json()
            except HTTPException:
                raise
            except (httpx.TimeoutException, httpx.RequestError, httpx.HTTPStatusError) as exc:
                last_exc = exc
                logger.warning(
                    "WAQI request failed (attempt %d/%d): %s",
                    attempt + 1,
                    max_retries + 1,
                    type(exc).__name__,
                )
                if attempt < max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue

    raise HTTPException(
        status_code=503,
        detail=f"Failed to connect to WAQI API: {type(last_exc).__name__ if last_exc else 'Unknown error'}",
    )


async def fetch_realtime_aqi(
    city: Optional[str] = None,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Fetch normalized real-time AQI and meteorological data from WAQI API
    with TTL caching and singleflight deduplication.
    """
    api_key = settings.waqi_api_key
    if not api_key:
        raise HTTPException(status_code=503, detail="WAQI API Key not configured.")

    if lat is not None and lon is not None:
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise HTTPException(status_code=422, detail="Coordinates out of valid Earth range.")
        feed = f"geo:{lat:.4f};{lon:.4f}"
        cache_key = f"waqi:geo:{lat:.3f}:{lon:.3f}"
        normalized_city = None
    elif city:
        normalized_city = normalize_city_query(city)
        if not normalized_city or len(normalized_city) > 100:
            raise HTTPException(status_code=422, detail="Invalid city name provided.")
        feed = quote(normalized_city, safe="")
        cache_key = f"waqi:city:{normalized_city.lower()}"
    else:
        raise HTTPException(status_code=400, detail="Either city or coordinates must be provided.")

    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    async with _get_lock(cache_key):
        cached = _get_cached(cache_key)
        if cached is not None:
            return cached

        url = f"{settings.WAQI_BASE_URL}/feed/{feed}/"
        payload = await _waqi_get_json(url, params={"token": api_key})

        status_flag = payload.get("status")
        if status_flag == "error":
            err_msg = str(payload.get("data", "Unknown station or location not found"))
            if "invalid key" in err_msg.lower():
                raise HTTPException(status_code=503, detail="WAQI API key rejected by upstream provider.")
            raise HTTPException(status_code=404, detail=f"WAQI Error: {err_msg}")
        if status_flag != "ok" or not isinstance(payload.get("data"), dict):
            raise HTTPException(status_code=502, detail="Unexpected response format from WAQI API.")

        normalized = _normalize_waqi_payload(payload["data"], requested_city=normalized_city)
        _set_cached(cache_key, normalized, settings.WAQI_CACHE_TTL_SECONDS)
        return normalized


async def _fetch_bounds_box(
    client: httpx.AsyncClient,
    api_key: str,
    lat_min: float,
    lon_min: float,
    lat_max: float,
    lon_max: float,
    semaphore: asyncio.Semaphore,
) -> List[Dict[str, Any]]:
    """Fetch stations inside a single bounding box under bounded concurrency."""
    url = f"{settings.WAQI_BASE_URL}/map/bounds/"
    params = {"token": api_key, "latlng": f"{lat_min:.3f},{lon_min:.3f},{lat_max:.3f},{lon_max:.3f}"}

    async with semaphore:
        for attempt in range(2):
            try:
                resp = await client.get(url, params=params)
                if resp.status_code == 429 and attempt == 0:
                    await asyncio.sleep(0.5)
                    continue
                resp.raise_for_status()
                body = resp.json()
                if body.get("status") != "ok":
                    return []
                stations = []
                for item in body.get("data", []):
                    aqi_int = _safe_int(item.get("aqi"))
                    lat_f = _safe_float(item.get("lat"))
                    lon_f = _safe_float(item.get("lon"))
                    if aqi_int is None or aqi_int < 0 or not is_within_india(lat_f, lon_f):
                        continue
                    station_name = (item.get("station") or {}).get("name") or "Unknown Station"
                    stations.append(
                        {
                            "uid": item.get("uid"),
                            "station": station_name,
                            "lat": lat_f,
                            "lon": lon_f,
                            "aqi": aqi_int,
                            "category": get_aqi_category(aqi_int),
                            "source": "waqi",
                        }
                    )
                return stations
            except Exception as exc:
                logger.warning("Bounds fetch attempt %d failed: %s", attempt + 1, type(exc).__name__)
                if attempt == 0:
                    await asyncio.sleep(0.3)
        return []


def build_regional_grid_10x10(stations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Aggregate real India station observations into a deterministic 10x10 regional grid
    using inverse-distance weighting (IDW) within a 2.5-degree influence radius,
    avoiding 100 independent external WAQI API calls per request.
    """
    if not stations:
        return []

    lat_step = (INDIA_LAT_MAX - INDIA_LAT_MIN) / 10.0
    lon_step = (INDIA_LON_MAX - INDIA_LON_MIN) / 10.0
    max_radius_deg = 2.5
    grid: List[Dict[str, Any]] = []

    for i in range(10):
        cell_lat_min = INDIA_LAT_MIN + i * lat_step
        cell_lat_max = cell_lat_min + lat_step
        center_lat = round((cell_lat_min + cell_lat_max) / 2.0, 4)

        for j in range(10):
            cell_lon_min = INDIA_LON_MIN + j * lon_step
            cell_lon_max = cell_lon_min + lon_step
            center_lon = round((cell_lon_min + cell_lon_max) / 2.0, 4)

            in_cell = [
                s for s in stations
                if cell_lat_min <= s["lat"] < cell_lat_max and cell_lon_min <= s["lon"] < cell_lon_max
            ]
            if in_cell:
                avg_aqi = round(sum(s["aqi"] for s in in_cell) / len(in_cell), 1)
                grid.append(
                    {
                        "row": i,
                        "col": j,
                        "lat": center_lat,
                        "lon": center_lon,
                        "aqi": avg_aqi,
                        "station_count": len(in_cell),
                        "interpolated": False,
                    }
                )
                continue

            # IDW over nearby real stations only (no unmonitored ocean extrapolation)
            weighted_sum = 0.0
            weight_total = 0.0
            nearby_count = 0
            for s in stations:
                dist = math.hypot(center_lat - s["lat"], center_lon - s["lon"])
                if dist <= max_radius_deg:
                    w = 1.0 / max(dist ** 2, 0.01)
                    weighted_sum += w * s["aqi"]
                    weight_total += w
                    nearby_count += 1

            if nearby_count > 0 and weight_total > 0:
                grid.append(
                    {
                        "row": i,
                        "col": j,
                        "lat": center_lat,
                        "lon": center_lon,
                        "aqi": round(weighted_sum / weight_total, 1),
                        "station_count": nearby_count,
                        "interpolated": True,
                    }
                )

    return grid


async def fetch_nationwide_aqi() -> Dict[str, Any]:
    """
    Retrieve deduplicated real WAQI stations across India using a quota-respectful
    3x3 spatial query (9 requests instead of 100) with TTL caching, singleflight lock,
    and deterministic 10x10 regional grid aggregation.
    """
    api_key = settings.waqi_api_key
    if not api_key:
        raise HTTPException(status_code=503, detail="WAQI API Key not configured.")

    cache_key = "waqi:nationwide:india"
    cached = _get_cached(cache_key)
    if cached is not None:
        return {**cached, "cached": True}

    async with _get_lock(cache_key):
        cached = _get_cached(cache_key)
        if cached is not None:
            return {**cached, "cached": True}

        # 3x3 grid across India bounds = 9 bounded calls (respects WAQI burst quota)
        lat_step = (INDIA_LAT_MAX - INDIA_LAT_MIN) / 3.0
        lon_step = (INDIA_LON_MAX - INDIA_LON_MIN) / 3.0
        boxes = [
            (
                INDIA_LAT_MIN + i * lat_step,
                INDIA_LON_MIN + j * lon_step,
                INDIA_LAT_MIN + (i + 1) * lat_step,
                INDIA_LON_MIN + (j + 1) * lon_step,
            )
            for i in range(3)
            for j in range(3)
        ]

        semaphore = asyncio.Semaphore(4)
        async with httpx.AsyncClient(timeout=settings.WAQI_TIMEOUT_SECONDS) as client:
            results = await asyncio.gather(
                *[_fetch_bounds_box(client, api_key, *box, semaphore) for box in boxes]
            )

        deduped: Dict[str, Dict[str, Any]] = {}
        for batch in results:
            for st in batch:
                uid_key = str(st["uid"]) if st.get("uid") is not None else f"{st['lat']:.3f},{st['lon']:.3f}"
                if uid_key not in deduped:
                    deduped[uid_key] = st

        stations = list(deduped.values())
        if not stations:
            raise HTTPException(
                status_code=503,
                detail="Unable to retrieve nationwide Indian stations from WAQI at this time.",
            )

        regional_grid = build_regional_grid_10x10(stations)
        payload = {
            "stations": stations,
            "grid_10x10": regional_grid,
            "count": len(stations),
            "grid_cells_covered": len(regional_grid),
            "quota_requests_used": len(boxes),
            "timestamp": datetime.now(IST_TZ).isoformat(),
            "cached": False,
        }
        _set_cached(cache_key, payload, settings.WAQI_NATIONWIDE_CACHE_TTL_SECONDS)
        return payload


async def search_india_locations(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    """
    Search Indian locations combining instant local fuzzy city matching
    and India-bounded OpenStreetMap Nominatim lookup.
    """
    cleaned = " ".join(query.strip().split())
    if len(cleaned) < 2:
        return []

    cache_key = f"search:{cleaned.lower()}:{limit}"
    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    results: List[Dict[str, Any]] = []
    seen_coords = set()

    # 1. Alias + local Indian cities substring & fuzzy matching
    q_lower = cleaned.lower()
    alias_target = CITY_ALIASES.get(q_lower)
    candidates: List[str] = []
    if alias_target and alias_target in INDIAN_CITIES:
        candidates.append(alias_target)

    for city_name in INDIAN_CITIES:
        if q_lower in city_name.lower() and city_name not in candidates:
            candidates.append(city_name)

    fuzzy_matches = difflib.get_close_matches(cleaned.title(), list(INDIAN_CITIES.keys()), n=5, cutoff=0.6)
    for m in fuzzy_matches:
        if m not in candidates:
            candidates.append(m)

    for city_name in candidates[:limit]:
        lat, lon = INDIAN_CITIES[city_name]
        coord_key = (round(lat, 2), round(lon, 2))
        if coord_key not in seen_coords:
            seen_coords.add(coord_key)
            results.append(
                {
                    "name": city_name,
                    "display_name": f"{city_name}, India",
                    "lat": lat,
                    "lon": lon,
                    "source": "india_directory",
                }
            )

    # 2. Enrich with India-bounded Nominatim query
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={
                    "q": cleaned,
                    "format": "json",
                    "limit": limit,
                    "countrycodes": "in",
                    "bounded": 1,
                    "viewbox": f"{INDIA_LON_MIN},{INDIA_LAT_MAX},{INDIA_LON_MAX},{INDIA_LAT_MIN}",
                },
                headers={"User-Agent": "AeroGuard/2.0 (AIColegion-2026)"},
            )
            if resp.status_code == 200:
                for item in resp.json():
                    lat_f = _safe_float(item.get("lat"))
                    lon_f = _safe_float(item.get("lon"))
                    if not is_within_india(lat_f, lon_f):
                        continue
                    coord_key = (round(lat_f, 2), round(lon_f, 2))
                    if coord_key in seen_coords:
                        continue
                    seen_coords.add(coord_key)
                    display = str(item.get("display_name") or cleaned)
                    results.append(
                        {
                            "name": display.split(",")[0].strip(),
                            "display_name": display,
                            "lat": lat_f,
                            "lon": lon_f,
                            "source": "nominatim",
                        }
                    )
    except Exception as exc:
        logger.info("Nominatim fallback to local directory for '%s': %s", cleaned, type(exc).__name__)

    final_results = results[:limit]
    _set_cached(cache_key, final_results, 300)
    return final_results


async def fetch_waqi_tile(z: int, x: int, y: int) -> Tuple[bytes, bool]:
    """
    Proxy official WAQI map tiles server-side with caching so the API token
    is never exposed to the browser. Returns (png_bytes, is_live).
    """
    if z < 0 or z > 18 or x < 0 or y < 0:
        return TRANSPARENT_1PX_PNG, False

    api_key = settings.waqi_api_key
    if not api_key:
        return TRANSPARENT_1PX_PNG, False

    cache_key = f"{z}/{x}/{y}"
    entry = _TILE_CACHE.get(cache_key)
    if entry and time.monotonic() < entry[0]:
        return entry[1], True

    url = f"https://tiles.waqi.info/tiles/usepa-aqi/{z}/{x}/{y}.png"
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(url, params={"token": api_key})
            if resp.status_code == 200 and resp.content.startswith(b"\x89PNG"):
                if len(_TILE_CACHE) > 512:
                    _TILE_CACHE.pop(next(iter(_TILE_CACHE)))
                _TILE_CACHE[cache_key] = (time.monotonic() + 1800, resp.content)
                return resp.content, True
    except Exception as exc:
        logger.debug("Tile proxy fallback (%s): %s", cache_key, type(exc).__name__)

    return TRANSPARENT_1PX_PNG, False


def get_causal_daily_aqi_from_waqi(waqi_data: Dict[str, Any]) -> List[Tuple[str, float]]:
    """
    Extract strictly non-future (day <= today IST) daily observations from WAQI's
    forecast.daily payload when present. Future dates (day > today) are excluded
    to prevent temporal leakage.
    """
    today_str = datetime.now(IST_TZ).strftime("%Y-%m-%d")
    daily = (waqi_data.get("forecast") or {}).get("daily") or {}
    # Prefer pm25 (primary driver of US-EPA AQI in India), fallback to pm10/o3
    series = daily.get("pm25") or daily.get("pm10") or daily.get("o3") or []
    causal_points: List[Tuple[str, float]] = []
    for entry in series:
        day = entry.get("day")
        avg_val = _safe_float(entry.get("avg"))
        if day and avg_val is not None and day <= today_str:
            causal_points.append((day, avg_val))
    causal_points.sort(key=lambda item: item[0])
    return causal_points


async def fetch_city_history(
    city: str,
    days: int = 14,
    ml_service: Optional[MLServiceClient] = None,
) -> Dict[str, Any]:
    """
    Retrieve verified historical observations for a city without fabricating random rows.
    Combines:
    1. Embedded 895-day Mumbai AQI ground-truth series from the fitted SARIMA artifact (when city is Mumbai).
    2. Live WAQI station reading + non-future WAQI daily window (day <= today) + runtime observation log.
    """
    normalized_city = normalize_city_query(city)
    if not normalized_city:
        raise HTTPException(status_code=422, detail="City name is required.")

    days = max(1, min(days, 90))
    history_map: Dict[str, Dict[str, Any]] = {}

    # 1. Include embedded historical daily AQI for Mumbai if available
    if normalized_city.lower() == "mumbai":
        try:
            series = await ml_service.historical_series(days) if ml_service is not None else []
            if series:
                for point in series:
                    day_str = str(point["date"])
                    history_map[day_str] = {
                        "date": day_str,
                        "aqi": round(float(point["aqi"]), 1),
                        "pm25": None,
                        "pm10": None,
                        "no2": None,
                        "o3": None,
                        "source": "historical_dataset",
                    }
        except Exception as exc:
            logger.warning("Could not load embedded historical series: %s", exc)

    # 2. Include runtime collected snapshots
    for rec in _OBSERVATION_LOG.get(normalized_city.lower(), []):
        d_str = rec.get("date")
        if d_str:
            history_map[d_str] = {
                "date": d_str,
                "aqi": rec.get("aqi"),
                "pm25": rec.get("pm25"),
                "pm10": rec.get("pm10"),
                "no2": rec.get("no2"),
                "o3": rec.get("o3"),
                "source": rec.get("source", "waqi_live"),
            }

    # 3. Fetch fresh live WAQI reading + causal past daily entries (day <= today)
    live_error: Optional[str] = None
    try:
        live = await fetch_realtime_aqi(city=normalized_city)
        for day_str, pm_avg in get_causal_daily_aqi_from_waqi(live):
            if day_str not in history_map:
                history_map[day_str] = {
                    "date": day_str,
                    "aqi": round(pm_avg, 1),
                    "pm25": round(pm_avg, 1),
                    "pm10": None,
                    "no2": None,
                    "o3": None,
                    "source": "waqi_daily_archive",
                }
        today_str = datetime.now(IST_TZ).strftime("%Y-%m-%d")
        pollutants = live.get("pollutants", {})
        history_map[today_str] = {
            "date": today_str,
            "aqi": live.get("aqi"),
            "pm25": pollutants.get("pm25"),
            "pm10": pollutants.get("pm10"),
            "no2": pollutants.get("no2"),
            "o3": pollutants.get("o3"),
            "source": "waqi_live",
        }
    except HTTPException as exc:
        live_error = str(exc.detail)
    except Exception as exc:
        live_error = str(exc)

    sorted_rows = [history_map[k] for k in sorted(history_map.keys())][-days:]

    if not sorted_rows and live_error:
        raise HTTPException(status_code=503, detail=live_error)

    return {
        "city": normalized_city,
        "days_requested": days,
        "data": sorted_rows,
        "data_available": len(sorted_rows) > 0,
        "limited_history": len(sorted_rows) < 3,
        "note": (
            None
            if len(sorted_rows) >= 3
            else "Only recent verified WAQI observations are available; multi-week pollutant history is not provided by the free WAQI feed for this station."
        ),
    }
