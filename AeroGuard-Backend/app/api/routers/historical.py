from datetime import datetime, timedelta, timezone
import statistics
from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.dependencies import get_ml_service
from app.services.ml_service import MLServiceClient, MLServiceError
from app.services.waqi_service import (
    fetch_city_history,
    fetch_realtime_aqi,
    get_causal_daily_aqi_from_waqi,
)

router = APIRouter(prefix="/api/v1/historical", tags=["Historical Analysis"])
analysis_router = APIRouter(prefix="/api/v1/historical-analysis", tags=["Historical Analysis"])
IST_TZ = timezone(timedelta(hours=5, minutes=30))


async def _forecast_impl(location: str, hours: int, ml_service: MLServiceClient):
    waqi_data = await fetch_realtime_aqi(city=location)
    causal_hist = [val for _, val in get_causal_daily_aqi_from_waqi(waqi_data)]
    response = await ml_service.forecast(
        forecast_type="hourly",
        location=waqi_data.get("station") or location,
        current_aqi=float(waqi_data["aqi"]),
        causal_daily_aqi=causal_hist,
        wind_speed=waqi_data.get("wind_speed"),
        humidity=waqi_data.get("humidity"),
    )
    base_fc = response.get("forecast")
    if not isinstance(base_fc, dict):
        raise MLServiceError(502, "ML inference service returned an invalid hourly forecast.")
    points = [
        {
            "timestamp": pt["timestamp"],
            "hour_offset": pt["hour_offset"],
            "aqi_forecast": pt["aqi"],
            "lower_bound": pt["lower_bound"],
            "upper_bound": pt["upper_bound"],
        }
        for pt in base_fc["forecast"][:hours]
    ]
    return {
        "status": "success",
        "location": base_fc["location_id"],
        "forecast_hours": len(points),
        "generated_at": base_fc["generated_at"],
        "model_type": base_fc["model_type"],
        "forecast": points,
        "summary": base_fc["summary"],
    }


async def _trends_impl(location: str, days: int, ml_service: MLServiceClient):
    hist = await fetch_city_history(city=location, days=days, ml_service=ml_service)
    rows = hist["data"]
    aqi_vals = [float(r["aqi"]) for r in rows if r.get("aqi") is not None]
    if not aqi_vals:
        raise HTTPException(status_code=404, detail=f"No verified AQI observations found for {location}.")

    mean_aqi = round(statistics.mean(aqi_vals), 1)
    std_aqi = round(statistics.pstdev(aqi_vals), 1) if len(aqi_vals) > 1 else 0.0
    min_aqi = round(min(aqi_vals), 1)
    max_aqi = round(max(aqi_vals), 1)
    recent_avg = round(statistics.mean(aqi_vals[-min(3, len(aqi_vals)):]), 1)

    if len(aqi_vals) >= 2:
        delta = aqi_vals[-1] - aqi_vals[0]
        overall_trend = "rising" if delta > 5 else ("falling" if delta < -5 else "stable")
    else:
        overall_trend = "insufficient_history"

    return {
        "status": "success",
        "location": hist["city"],
        "analysis_period": f"{len(rows)} day(s) verified",
        "analyzed_at": datetime.now(IST_TZ).isoformat(),
        "data_available": hist["data_available"],
        "limited_history": hist["limited_history"],
        "statistics": {
            "mean_aqi": mean_aqi,
            "std_deviation": std_aqi,
            "min_aqi": min_aqi,
            "max_aqi": max_aqi,
            "recent_average": recent_avg,
        },
        "trends": {
            "overall_trend": overall_trend,
            "volatility": std_aqi,
        },
        "note": hist.get("note"),
    }


async def _patterns_impl(location: str, ml_service: MLServiceClient):
    hist = await fetch_city_history(city=location, days=30, ml_service=ml_service)
    rows = hist["data"]
    weekday_vals = []
    weekend_vals = []
    for r in rows:
        if r.get("aqi") is None or not r.get("date"):
            continue
        dt = datetime.strptime(r["date"], "%Y-%m-%d")
        if dt.weekday() >= 5:
            weekend_vals.append(float(r["aqi"]))
        else:
            weekday_vals.append(float(r["aqi"]))

    has_patterns = len(weekday_vals) >= 3 and len(weekend_vals) >= 1
    return {
        "status": "success",
        "location": hist["city"],
        "analyzed_at": datetime.now(IST_TZ).isoformat(),
        "data_available": has_patterns,
        "weekly_patterns": {
            "weekday_avg": round(statistics.mean(weekday_vals), 1) if weekday_vals else None,
            "weekend_avg": round(statistics.mean(weekend_vals), 1) if weekend_vals else None,
        },
        "observations_analyzed": len(rows),
        "note": (
            None
            if has_patterns
            else "Insufficient multi-week daily observations for weekly pattern decomposition."
        ),
    }


@router.get("/forecast")
async def get_historical_forecast(
    location: str = Query(default="Mumbai", min_length=1),
    hours: int = Query(default=6, ge=1, le=24),
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    return await _forecast_impl(location, hours, ml_service)


@router.get("/trends")
async def get_historical_trends(
    location: str = Query(default="Mumbai", min_length=1),
    days: int = Query(default=14, ge=1, le=90),
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    return await _trends_impl(location, days, ml_service)


@router.get("/patterns")
async def get_historical_patterns(
    location: str = Query(default="Mumbai", min_length=1),
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    return await _patterns_impl(location, ml_service)


@analysis_router.get("/forecast")
async def get_analysis_forecast(
    location: str = Query(default="Mumbai", min_length=1),
    hours: int = Query(default=6, ge=1, le=24),
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    return await _forecast_impl(location, hours, ml_service)


@analysis_router.get("/trends")
async def get_analysis_trends(
    location: str = Query(default="Mumbai", min_length=1),
    days: int = Query(default=14, ge=1, le=90),
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    return await _trends_impl(location, days, ml_service)


@analysis_router.get("/patterns")
async def get_analysis_patterns(
    location: str = Query(default="Mumbai", min_length=1),
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    return await _patterns_impl(location, ml_service)
