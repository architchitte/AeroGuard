import logging
from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.dependencies import get_ml_service
from app.schemas.ai_schema import BriefingResponse, ExplainForecastRequest, ExplainForecastResponse
from app.services.groq_service import explain_forecast, generate_health_briefing
from app.services.ml_service import MLServiceClient
from app.services.waqi_service import fetch_realtime_aqi, get_causal_daily_aqi_from_waqi

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/ai", tags=["AI Explainability"])


@router.get("/briefing", response_model=BriefingResponse)
async def get_briefing(
    city: str = Query(..., min_length=1, max_length=100, description="The city to generate the briefing for"),
    persona: str = Query("General Public", min_length=1, max_length=64, description="Target persona"),
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    """
    Generate a grounded AI environmental health briefing for a given city and persona
    using Groq LLM (or deterministic fallback) backed by live WAQI and ML forecast telemetry.
    """
    clean_city = city.strip()
    if not clean_city:
        raise HTTPException(status_code=422, detail="City query parameter cannot be empty.")

    forecast_summary = None
    try:
        waqi_data = await fetch_realtime_aqi(city=clean_city)
        if waqi_data.get("aqi") is not None:
            causal_hist = [val for _, val in get_causal_daily_aqi_from_waqi(waqi_data)]
            forecast_response = await ml_service.forecast(
                forecast_type="hourly",
                location=clean_city,
                current_aqi=waqi_data["aqi"],
                causal_daily_aqi=causal_hist,
                wind_speed=waqi_data.get("wind_speed"),
                humidity=waqi_data.get("humidity"),
            )
            fc = forecast_response.get("forecast") or {}
            forecast_summary = fc.get("summary")
    except Exception as exc:
        logger.debug("Optional forecast context skipped in briefing for %s: %s", clean_city, exc)

    result = await generate_health_briefing(
        city=clean_city,
        persona=persona,
        forecast_summary=forecast_summary,
    )
    return BriefingResponse(**result)


@router.post("/explain-forecast", response_model=ExplainForecastResponse)
async def explain_forecast_endpoint(request: ExplainForecastRequest):
    """Explain an AQI forecast using Groq LLM with deterministic fallback."""
    result = await explain_forecast(request)
    return ExplainForecastResponse(**result)
