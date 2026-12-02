from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from app.core.config import settings
from app.api.dependencies import get_ml_service
from app.services.ml_service import MLServiceClient
from app.services.waqi_service import (
    POPULAR_INDIAN_CITIES,
    fetch_city_history,
    fetch_nationwide_aqi,
    fetch_realtime_aqi,
    fetch_waqi_tile,
    search_india_locations,
)

router = APIRouter(prefix="/api/v1/realtime-aqi", tags=["Realtime AQI"])


@router.get("/city/{city_name}")
async def get_city_aqi(city_name: str):
    """Fetch normalized real-time AQI data for a specific city via WAQI."""
    data = await fetch_realtime_aqi(city=city_name)
    return {"status": "success", "city": data.get("station", city_name), "data": data}


@router.get("/coordinates")
async def get_coordinates_aqi(
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
):
    """Fetch normalized real-time AQI data based on coordinates via WAQI."""
    data = await fetch_realtime_aqi(lat=latitude, lon=longitude)
    return {"status": "success", "data": data}


@router.get("/popular-cities")
async def get_popular_cities():
    """Return curated list of 45+ monitored Indian cities."""
    return {"status": "success", "count": len(POPULAR_INDIAN_CITIES), "data": POPULAR_INDIAN_CITIES}


@router.get("/history/{city}")
async def get_history(
    city: str,
    days: int = Query(default=14, ge=1, le=90),
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    """Return verified historical observations for a city without fabricating synthetic readings."""
    result = await fetch_city_history(city=city, days=days, ml_service=ml_service)
    return {"status": "success", **result}


@router.get("/nationwide")
async def get_nationwide_heatmap():
    """
    Fetch real WAQI station observations across India using a quota-respectful
    spatial grid + 10x10 regional aggregation and caching.
    """
    payload = await fetch_nationwide_aqi()
    return {
        "status": "success",
        "count": payload["count"],
        "data": payload["stations"],
        "grid_10x10": payload["grid_10x10"],
        "grid_cells_covered": payload["grid_cells_covered"],
        "quota_requests_used": payload["quota_requests_used"],
        "cached": payload["cached"],
        "timestamp": payload["timestamp"],
    }


@router.get("/search")
async def search_location(
    q: str = Query(..., min_length=1, max_length=100, description="Search query restricted to India"),
    limit: int = Query(default=8, ge=1, le=20),
):
    """Search Indian locations using fuzzy local directory matching and India-bounded Nominatim."""
    clean_q = q.strip()
    if len(clean_q) < 2:
        return {"status": "success", "count": 0, "results": []}
    results = await search_india_locations(query=clean_q, limit=limit)
    return {"status": "success", "count": len(results), "results": results}


@router.get("/tiles/{z}/{x}/{y}.png")
async def get_map_tile(z: int, x: int, y: int):
    """Proxy official WAQI map tiles server-side without exposing API keys."""
    png_bytes, is_live = await fetch_waqi_tile(z=z, x=x, y=y)
    headers = {
        "Cache-Control": "public, max-age=1800" if is_live else "no-cache",
        "X-Attribution": "World Air Quality Index Project",
    }
    return Response(content=png_bytes, media_type="image/png", headers=headers)


@router.get("/health")
async def realtime_health():
    """Check whether WAQI integration is configured."""
    return {
        "status": "operational" if settings.waqi_api_key else "not_configured",
        "service": "Realtime WAQI",
    }
